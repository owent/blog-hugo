"""用 Transformers 训练使用手写 KDA 和 MLA 的小型语言模型，并加载导出的模型生成文本。

准备与设备匹配的 PyTorch，再安装本例依赖：
    python -m pip install "transformers[torch]==5.24.0" "datasets==5.2.0"

将本脚本放入训练工作目录，在 dataset 中准备 MiniMind tokenizer 和 JSONL 语料后运行：
    python 2616-llm-train-hf.py pretrain dataset/pretrain_t2t_mini.jsonl
    python 2616-llm-train-hf.py sft dataset/sft_t2t_mini.jsonl
    python 2616-llm-train-hf.py generate "用一句话解释梯度累积。"

pretrain 读取 {"text": "..."}，sft 读取 {"conversations": [{"role": ..., "content": ...}, ...]}。
长期使用的参数统一在 LLM_TRAIN_SETTINGS 中修改。命令行参数可覆盖本次运行的默认值。
预训练默认使用 8 层、宽度 768 的 MoE。小规模试跑可加 --hidden-size 128，稠密模型用 --dense。
保留原数据和训练参数，加 --resume 可恢复本阶段最新的 Trainer 检查点。
SFT 按模板处理原始消息，省去教学版随机添加系统提示和移除空思考块的数据增强。
用 generate --raw --model out/pretrain "开头文字" 可检查预训练模型的续写。

手写混合注意力的试验命令（small-*.jsonl 为自行截取的小份语料）：
    python 2616-llm-train-hf.py pretrain small-text.jsonl --hidden-size 64 --max-length 64 --output out/hybrid
    python 2616-llm-train-hf.py sft small-chat.jsonl --model out/hybrid --output out/hybrid-sft --max-length 64
    python 2616-llm-train-hf.py generate --model out/hybrid-sft "你好"
KDA 用 PyTorch 实现块内矩阵计算和块间递推。块内衰减张量按块长平方增长，且训练反向图会跨全序列保留这些 FP32 中间张量，试验可从短序列开始。
KDA 递推与分块计算见 Kimi Linear 技术报告第 3 节及附录 B。3∶1 层排列及 NoPE MLA 见第 4 节。
https://arxiv.org/html/2510.26692v2
"""

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import torch
from torch import nn
from torch.nn import functional as F
from datasets import load_dataset
from transformers import (
    AutoConfig,
    AutoModelForCausalLM,
    AutoTokenizer,
    DataCollatorForSeq2Seq,
    DynamicCache,
    GenerationConfig,
    GenerationMixin,
    PreTrainedConfig,
    PreTrainedModel,
    Trainer,
    TrainingArguments,
    set_seed,
)
from transformers.modeling_outputs import MoeCausalLMOutputWithPast
from transformers.models.llama.modeling_llama import LlamaMLP
from transformers.models.mixtral.modeling_mixtral import (
    MixtralExperts,
    MixtralTopKRouter,
    load_balancing_loss_func,
)
from transformers.trainer_utils import get_last_checkpoint


# ==================== 参数配置 ====================
@dataclass
class ModelSettings:
    hidden_size: int
    num_hidden_layers: int
    num_attention_heads: int
    intermediate_size: int | None
    ffn_multiplier: float
    ffn_multiple_of: int
    rms_norm_eps: float
    max_position_embeddings: int
    tie_word_embeddings: bool
    use_moe: bool
    moe_num_experts: int
    moe_num_experts_per_tok: int
    router_aux_loss_coef: float
    layer_pattern: tuple[Literal["kda", "mla"], ...]
    kda_conv_kernel_size: int
    kda_qk_eps: float
    kda_rate_range: tuple[float, float]
    kda_dt_range: tuple[float, float]
    mla_kv_rank: int | None
    mla_shared_dim: int | None


@dataclass
class TrainSettings:
    seed: int
    epochs: int
    batch_size: int
    accumulation_steps: int
    learning_rate: float
    lr_scheduler_type: str
    lr_scheduler_kwargs: dict
    weight_decay: float
    grad_clip: float
    bf16: bool | None
    logging_steps: int
    report_to: str


@dataclass
class LoaderSettings:
    tokenizer_path: str
    data_item_max_length: int


@dataclass
class SaveSettings:
    dir: str
    step_interval: int
    total_limit: int


@dataclass
class GenerateSettings:
    max_new_tokens: int
    do_sample: bool
    temperature: float
    top_p: float
    use_cache: bool
    device: str | None


@dataclass
class LLMTrainConfigureAll:
    param: ModelSettings
    train: TrainSettings
    loader: LoaderSettings
    save: SaveSettings
    generate: GenerateSettings


LLM_TRAIN_SETTINGS = LLMTrainConfigureAll(
    param=ModelSettings(
        hidden_size=768,
        num_hidden_layers=8,
        num_attention_heads=8,
        # 指定 intermediate_size 可直接设定 FFN 宽度。None 时把实际 H 乘以系数，再向上对齐。
        intermediate_size=None,
        ffn_multiplier=math.pi,
        ffn_multiple_of=64,
        rms_norm_eps=1e-6,
        max_position_embeddings=32768,
        tie_word_embeddings=True,
        use_moe=True,
        moe_num_experts=8,
        moe_num_experts_per_tok=2,
        router_aux_loss_coef=5e-4,
        # KDA 论文中的 Decoder Block 按此顺序重复。默认每四层包含三层 KDA 和一层全局 MLA。
        layer_pattern=("kda", "kda", "kda", "mla"),
        kda_conv_kernel_size=4,
        kda_qk_eps=1e-6,
        kda_rate_range=(1.0, 16.0),
        kda_dt_range=(1e-3, 1e-1),  # 衰减率 A 均匀取样，dt 在对数尺度取样
        mla_kv_rank=None,
        mla_shared_dim=None,  # None 时分别取 2·head_dim 和 ⌊head_dim/2⌋
    ),
    train=TrainSettings(
        seed=42,
        epochs=2,
        batch_size=1,
        accumulation_steps=8,
        learning_rate=2e-5,
        lr_scheduler_type="cosine_with_min_lr",
        lr_scheduler_kwargs={"min_lr_rate": 0.1},
        weight_decay=0.01,
        grad_clip=1.0,
        bf16=None,  # None 时在支持 BF16 的 CUDA 设备上启用
        logging_steps=10,
        report_to="none",
    ),
    loader=LoaderSettings(
        tokenizer_path="dataset/minimind-tokenizer", data_item_max_length=2048
    ),
    save=SaveSettings(
        dir="out", step_interval=125, total_limit=2
    ),  # 间隔按优化器更新步数计
    generate=GenerateSettings(
        max_new_tokens=128,
        do_sample=True,
        temperature=0.85,
        top_p=0.85,
        use_cache=True,
        device=None,  # None 时优先 CUDA，其次 CPU，也可指定 "cpu" 或 "cuda:0"
    ),
)


# ==================== 手写混合注意力 ====================
class HybridConfig(PreTrainedConfig):
    model_type = "owent_kda_mla"
    attribute_map = {"num_experts": "num_local_experts"}
    vocab_size: int
    bos_token_id: int
    eos_token_id: int | list[int]
    pad_token_id: int
    tie_word_embeddings: bool
    hidden_size: int
    intermediate_size: int
    num_hidden_layers: int
    num_attention_heads: int
    rms_norm_eps: float
    max_position_embeddings: int
    num_local_experts: int
    num_experts_per_tok: int
    router_aux_loss_coef: float
    hidden_act: str = "silu"
    initializer_range: float = 0.02
    use_cache: bool = True
    dense_ffn: bool = False
    mlp_bias: bool = False  # LlamaMLP 的投影配置
    layer_types: list[str] | None = None
    # 为兼容早期导出的 config.json（只记录了 layer_types），以下缺省值还原旧权重的结构与数值行为。
    # 新建模型时由 LLM_TRAIN_SETTINGS 传入实际参数，随模型一起保存。
    kda_conv_kernel_size: int = 4
    kda_qk_eps: float = 1e-6
    kda_rate_range: list[float] | tuple[float, float] = (1.0, 16.0)
    kda_dt_range: list[float] | tuple[float, float] = (1e-3, 1e-1)
    mla_kv_rank: int | None = None
    mla_shared_dim: int | None = None

    def __post_init__(self, **kwargs):
        # 兼容早期借用 Mixtral 配置类导出的检查点；这些旧字段从未参与手写层的计算。
        for name in (
            "num_key_value_heads",
            "rope_parameters",
            "head_dim",
            "sliding_window",
            "attention_dropout",
            "router_jitter_noise",
        ):
            kwargs.pop(name, None)
        # 兼容旧训练检查点写入的临时开关；现在是否收集路由分数由本次前向的标签或显式请求决定。
        kwargs.pop("output_router_logits", None)
        if self.layer_types is None:
            names = {"kda": "linear_attention", "mla": "full_attention"}
            layers = LLM_TRAIN_SETTINGS.param.layer_pattern
            if "mla" not in layers or any(kind not in names for kind in layers):
                raise ValueError(
                    "layer_pattern 可包含 kda 和 mla，缓存需要至少一层 mla 记录历史长度"
                )
            pattern = [names[kind] for kind in layers]
            if self.num_hidden_layers % len(pattern):
                raise ValueError("层数必须是混合注意力周期的整数倍")
            # layer_pattern 配置的是层排列周期（顺序与比例），实际总层数仍由 num_hidden_layers 决定。
            self.layer_types = pattern * (self.num_hidden_layers // len(pattern))
        if (
            self.num_attention_heads <= 0
            or self.hidden_size <= 0
            or self.hidden_size % self.num_attention_heads
        ):
            raise ValueError("hidden_size 必须能均分给正数个注意力头")
        head_dim = self.hidden_size // self.num_attention_heads
        if self.mla_kv_rank is None:
            self.mla_kv_rank = 2 * head_dim
        if self.mla_shared_dim is None:
            self.mla_shared_dim = head_dim // 2
        if (
            min(self.kda_conv_kernel_size, self.mla_kv_rank, self.mla_shared_dim) < 1
            or self.kda_qk_eps <= 0
        ):
            raise ValueError("KDA 卷积宽度、Q/K 归一化 ε 和 MLA 维度必须为正数")
        for bounds in (self.kda_rate_range, self.kda_dt_range):
            if len(bounds) != 2 or not 0 < bounds[0] <= bounds[1]:
                raise ValueError("KDA 初始化区间必须满足 0 < 下界 ≤ 上界")
        super().__post_init__(**kwargs)


class KimiLinearDeltaAttention(nn.Module):
    """分块 KDA，S 的最后两维分别是 Key 维度和 Value 维度。"""

    # 块内按位置对和 Key 通道构造衰减张量，用较短的块限制 FP32 中间张量大小。
    _chunk_size = 16
    _chunks_per_group = 64
    _groups_per_prefill_tile = 8

    def __init__(self, config, layer_idx):
        super().__init__()
        width = config.hidden_size
        self.heads = config.num_attention_heads
        self.dim = width // self.heads
        self.layer_idx = layer_idx
        self.qkv = nn.Linear(width, 3 * width, bias=False)
        # 每个 Q/K/V 通道独立卷积。宽度为 K 的窗口包含当前输入与前 K−1 个有效位置。
        # x → qkv(x) → 短卷积 → SiLU → 拆成 q、k、v → q、k 做 L2 归一化 → 递推
        self.conv = nn.Conv1d(
            3 * width,
            3 * width,
            config.kda_conv_kernel_size,
            groups=3 * width,
            bias=False,
        )
        self.qk_eps = config.kda_qk_eps
        # 门控衰减的低秩投影层，先降维再升维是为了减少计算量。
        self.forget = nn.Sequential(
            nn.Linear(width, self.dim, bias=False), nn.Linear(self.dim, width)
        )
        self.log_rate = nn.Parameter(torch.zeros(self.heads, 1))
        self.write = nn.Linear(width, self.heads, bias=False)
        self.gate = nn.Sequential(
            nn.Linear(width, self.dim, bias=False),
            nn.Linear(self.dim, width, bias=False),
        )
        self.norm = nn.RMSNorm(self.dim, eps=config.rms_norm_eps)
        self.out = nn.Linear(width, width, bias=False)

    def _short_convolution(self, qkv, valid, history, all_valid):
        # qkv 的布局是 (B, length, 3*width)
        batch, length, _ = qkv.shape
        # kernel 的布局是 (3*width, kda_conv_kernel_size)
        kernel = self.conv.weight[:, 0].to(qkv.dtype)
        # history 的布局是 (B, 3*width, history_size)，其中 history_size = max(1, K - 1)
        kernel_size, history_size = kernel.shape[-1], history.shape[-1]
        # Decode时只有一个token比较简单，直接剔除第一个追加最后一个即可
        if length == 1:
            sequence = torch.cat((history, qkv.transpose(1, 2)), dim=-1)
            filtered = (sequence[..., -kernel_size:] * kernel).sum(-1).unsqueeze(1)
            next_history = torch.where(
                valid[:, None, :], sequence[..., -history_size:], history
            )
            return filtered.masked_fill(~valid.unsqueeze(-1), 0), next_history

        # 有 PAD 时将有效 token 放在前面，卷积按有效位置前进，历史也只随有效 token 更新。
        packed = qkv
        if not all_valid:
            # consumed 布局 (B, length): 每个位置处“截至当前（含）的有效 token 数”
            consumed = valid.long().cumsum(dim=-1)
            positions = torch.arange(length, device=qkv.device)
            # packed_index 布局 (B, length)
            # 这个packed_index索引就把有效数据放前面，pad放后面了
            packed_index = torch.where(
                # 在 PAD 分支中，positions - consumed 表示当前位置前面有多少个 PAD
                valid,
                consumed - 1,
                consumed[:, -1:] + positions - consumed,
            )
            # packed[i, index[i, j, c], c] = qkv[i, j, c], 相当于把有效token的qkv放到前面
            packed = torch.empty_like(qkv).scatter(
                1, packed_index.unsqueeze(-1).expand_as(qkv), qkv
            )
        # 历史叠加有效token
        sequence = torch.cat((history.transpose(1, 2), packed), dim=1)

        # z[i,c] = Σ_r sequence[i+offset+r,c] · kernel[c,r]。每次只读取一个偏移的切片。
        # K=1 时跳过缓存用的占位槽。低精度乘积在 FP32 中相加。
        # 因果深度可分离短卷积；在 Q/K/V 前加短卷积与 SiLU 的结构沿袭自 Mamba / DeltaNet / Kimi Linear 系列。
        offset = history_size + 1 - kernel_size
        accum_dtype = (
            torch.float32 if qkv.dtype in (torch.float16, torch.bfloat16) else qkv.dtype
        )
        filtered = (sequence[:, offset : offset + length] * kernel[:, 0]).to(
            accum_dtype
        )
        for tap in range(1, kernel_size):
            start = offset + tap
            filtered.add_(sequence[:, start : start + length] * kernel[:, tap])
        # 沿用当前设备和 autocast 对 sum 的输出 dtype，CPU BF16 等配置仍在归约后舍入一次。
        filtered = filtered.to(kernel[:0].sum().dtype)
        if all_valid:
            # 单独复制少量尾部位置，缓存无须持有整段投影。
            return filtered, sequence[:, -history_size:].transpose(1, 2).clone()

        # 如果存在 PAD，把压实后的有效结果还原回原始位置，再将 PAD 位置置零
        batch_index = torch.arange(batch, device=qkv.device)[:, None]
        # (consumed - 1).clamp_min(0) 用于把filtered的压实有效token的位置转回成原始位置
        filtered = filtered[batch_index, (consumed - 1).clamp_min(0)].masked_fill(
            ~valid.unsqueeze(-1), 0
        )
        tail = consumed[:, -1:] + torch.arange(history_size, device=qkv.device)
        return filtered, sequence[batch_index, tail].transpose(1, 2)

    def _chunk_coefficients(self, q, k, log_decay):
        # 输入的 q, k, log_decay 布局都是 (B, heads, N, C, d)
        positions = torch.arange(q.shape[-2], device=q.device)
        # earlier 为按位置的严格下三角布尔掩码（i > j，不含对角线）
        earlier = positions[:, None] > positions[None, :]
        # 省略批次、头和块编号，块内位置从 1 编号。gamma[i] = p_{0→i}，即论文的 γᵢ。
        gamma = log_decay.cumsum(dim=-2).exp()
        # p_{j→i} = exp(Σ_{j<u≤i} log α_u)，对角线为 1，未来位置 j > i 置零。
        # 直接累加所需区间，避免两个很小的累计保留率相除。
        # log_between -> (..., C, C, d)，用 ~earlier 把对角线及上三角置零后，非零部分仍是严格下三角阵
        log_between = log_decay.unsqueeze(-2).masked_fill(~earlier.unsqueeze(-1), 0)
        between = (
            # 累计起来，构造 p_{j→i} = exp(Σ_{j<u≤i} log α_u)
            log_between.cumsum(dim=-3)
            .masked_fill(earlier.T.unsqueeze(-1), -torch.inf)
            .exp()
        )

        # k 先变换为              (B, heads, N, 1,   C,   d)
        # 然后和 between 逐元素乘 (B, heads, N, C,   C,   d)
        # decayed_keys 的布局是   (B, heads, N, C_i, C_j, d)
        # 这里 i 对应文章的 u、j 对应文章的 v，结果即 p_{j→i} ⊙ k_j（对应文章中 (γ_{s+u} ⊘ γ_{s+v}) ⊙ k_{s+v}）
        #   用在计算 o_{s+u} 的第二个公式，以及构造计算 e_{s+u} 所需的严格下三角阵 H_{uv}
        decayed_keys = between * k.unsqueeze(-3)

        # decayed_keys 的布局是                (B, heads, N, C_i, C_j, d)
        # torch.stack((k, q), dim=-1) 的布局是 (B, heads, N, C,   d,   2)，这里的 k 对应文章中的 k_{s+u}
        # key_key[i,j] = k_iᵀ (p_{j→i} ⊙ k_j)，query_key[i,j] = q_iᵀ (p_{j→i} ⊙ k_j)。
        key_key, query_key = (decayed_keys @ torch.stack((k, q), dim=-1)).unbind(-1)
        # decayed_keys[..., -1, :, :].contiguous() 取块末位置 C_i 的最后一行（i = C），各列对应块末状态 S_{s+C} 中 Σ_{v=1}^{C} 的 Γ_end ⊙ K
        #   contiguous() 用于复制数据到紧凑布局，并丢掉原始的大中间张量以节省显存
        #   输出的布局是 (B, heads, N, C, d)
        return gamma, key_key, query_key, decayed_keys[..., -1, :, :].contiguous()

    def _chunk_group(self, q, k, v, log_decay, beta, state, count):
        # q、k、v 和 log_decay 的布局均为 [B, heads, L_group, dim]，beta 为 [B, heads, L_group, 1]（L_group = N*C，尾块时 <= C）。
        # 单 token 解码按式 (1) 直接更新状态，省去三角求解。
        if q.shape[-2] == 1:
            # D_t = diag(α_t) S_{t-1}，exp(log α_t) 沿 Value 维广播。
            decayed = log_decay.squeeze(-2).exp().unsqueeze(-1) * state
            # 代码用行向量存放 q_tᵀ、k_tᵀ、v_tᵀ。误差项 e_tᵀ = β_t (v_tᵀ - k_tᵀ D_t)，S_t = D_t + k_t e_tᵀ。
            error_term = beta * (v - k @ decayed)
            updated = decayed + k.transpose(-1, -2) @ error_term
            # o_tᵀ = q_tᵀ S_t。
            return q @ updated, updated

        # 布局调整为 [B,heads,N,C,dim]，N=count 是组内块数，取 2 的幂。每块有独立的 C×C 三角系统。
        q, k, v, log_decay, beta = (
            t.unflatten(-2, (count, -1)) for t in (q, k, v, log_decay, beta)
        )
        # gamma[i] = p_{0→i}，即论文的 γᵢ。布局 (B, heads, N, C, d)
        # key_key[i,j] = k_iᵀ (p_{j→i} ⊙ k_j)， 用于构造文章中 H 三角阵。布局 (B, heads, N, C_i, C_j)
        # query_key[i,j] = q_iᵀ (p_{j→i} ⊙ k_j)。布局 (B, heads, N, C_i, C_j)
        gamma, key_key, query_key, end_keys = self._chunk_coefficients(q, k, log_decay)
        # end_keys_t 布局 (B, heads, N, d, C)
        end_keys_t = end_keys.transpose(-1, -2)  # 第 j 列是 p_{j→C} ⊙ k_j。
        # 式 (6)。M = (I + H_γ)⁻¹ B（即文章中的 T_γ），H_γ[i,j] = β_i · key_key[i,j]（j < i），B = diag(β)。
        #   对应文章中的 H 下三角阵，这里 tril(-1) 把对角线置为 0，严格对应文章中公式
        h_gamma = beta * key_key.tril(-1)

        def apply_m(x):
            # 解 (I + H_γ) Y = B X 即得 M X（即 T_γ X）。unitriangular=True 将对角线按 1 读取，对应公式中的 I。
            #   h_gamma 与 unitriangular=True 组成等式左边的 (I + H_γ)；
            #   count == 1 时 X 为 V - (Γ_pre ⊙ K) S_in，count > 1 时 X 为拼接的 [V, Γ_pre ⊙ K]。
            # 输出形状是 (B, heads, N, C, x.shape[-1])
            return torch.linalg.solve_triangular(
                h_gamma, beta * x, upper=False, unitriangular=True
            )

        # 块间传递的状态 state (即文章中的 S) 的布局 (B, heads, d, d) -> (B, heads, 1, d, d)
        initial = state.unsqueeze(-3)
        if count == 1:
            # 已知块首状态时，文章中的公式为 (I_C + H_γ) E = B V - B (Γ_pre ⊙ K) S_in。
            # 右端第 i 行是 β_i [v_iᵀ - (p_{0→i} ⊙ k_i)ᵀ S_in]，解 E 的每行是误差项 e_iᵀ。
            error_term = apply_m(v - (gamma * k) @ initial)
            # 式 (8)。S_out = diag(p_{0→C}) S_in + Σ_j (p_{j→C} ⊙ k_j) e_jᵀ。
            next_state = (
                # gamma[..., -1, :, None] 布局为 (B, heads, 1, d, 1)，取块末累计衰减 γ_{s+C}，沿 Value 维广播等价于左乘 Diag(γ_{s+C})
                gamma[..., -1, :, None] * initial
                + end_keys_t @ error_term
            ).squeeze(-3)
            # 这个分支对应原公式，最后再把下一个块状态 S 转回原来的布局
        else:
            # 式 (7)。一次批量求解得到 U_γ = T_γ V 和 W_γ = T_γ (Γ_pre ⊙ K)（其中 T_γ 即上面的 M）。
            #   由 (I_C + H_γ) T_γ = B 和 (I_C + H_γ) E = B (V - (Γ_pre ⊙ K) S_in)，
            #   按 WY 表示可得 E = T_γ (V - (Γ_pre ⊙ K) S_in) = U_γ - W_γ S_in。
            # 若先显式求 T_γ，需将单位矩阵代入三角求解再分别右乘 V 和 Γ_pre ⊙ K；
            # 这里利用线性算子的分块性质，把 V 和 Γ_pre ⊙ K 沿最后一维拼成 [V, Γ_pre ⊙ K] 一次求解再 split，省去显式求 T_γ 或两次三角求解。
            u, w = apply_m(torch.cat((v, gamma * k), dim=-1)).split(
                (v.shape[-1], k.shape[-1]), dim=-1
            )
            # 将 E = U - W S_in 代入式 (8)，得到式 (2)–(3) 的 S_out = P S_in + H。
            # transition 为 P，update 为 H。先求所有块首状态，再并行计算整组的 E 和 O。
            #   torch.diag_embed(gamma[..., -1, :]) 取 C 维度的最后一行，再将最后一维转为对角阵。布局是 (B, heads, N, d, d)
            #   end_keys_t 已经包含了到块末的衰减 p_{j→C}
            #   transition 对应文章里的 P
            transition = torch.diag_embed(gamma[..., -1, :]) - end_keys_t @ w
            # 同理，这里 update 对应文章里的 H
            update = end_keys_t @ u
            # 代入 S_in 算下一块的状态
            initial, next_state = self._chunk_states(transition, update, initial)
            error_term = u - w @ initial

        # 式 (9)。o_iᵀ = (p_{0→i} ⊙ q_i)ᵀ S_in + Σ_{j≤i} query_key[i,j] e_jᵀ，包含 j = i 的写入。
        #   这里就是按文章中的 o_t 的输出公式计算
        output = (gamma * q) @ initial + query_key @ error_term
        return output.flatten(-3, -2), next_state

    @staticmethod
    def _chunk_states(transition, update, initial):
        # 向上合并相邻块的状态变换。后块接收前块的输出，所以 P = P_后 P_前，H = P_后 H_前 + H_后。
        levels = []
        # shape[-3] 是一个 group 内并行算好的 N 个块，这里先按上面的 P、H 规则逐层（树形）合并参数
        while transition.shape[-3] > 1:
            left = transition[..., ::2, :, :]
            right = transition[..., 1::2, :, :]
            left_update = update[..., ::2, :, :]
            levels.append((left, left_update))
            transition = right @ left
            update = right @ left_update + update[..., 1::2, :, :]

        # 最后再逐层向下递推代入初始状态 S_in
        # 从组首状态向下求各块的初始状态。左块沿用父节点的初始状态，右块接收左块的末状态。
        next_state = (transition @ initial + update).squeeze(-3)
        # 原始 S_in 是上一组（group）最后一个块结束后的状态。
        # 这里从组首状态向下算出组内全部 N 个块各自的初始状态 S，方便后面每块并行计算 error_term 和 output。
        for left, left_update in reversed(levels):
            right_initial = left @ initial + left_update
            initial = torch.stack((initial, right_initial), dim=-3).flatten(-4, -3)

        return initial, next_state

    # 逐 token 公式（Kimi Linear 式 1）。S 的布局为 [d_key, d_value]。
    # D_t = diag(α_t) S_{t-1}，误差项 e_t = β_t (v_t - D_tᵀ k_t)，对应 DeltaNet 论文的 error term。
    # S_t = D_t + k_t e_tᵀ，o_t = S_tᵀ q_t。
    # 对一个长度为 C 的块，记 p_{j→i} = ∏_{u=j+1}^{i} α_u，其中 p_{i→i}=1。
    # S_i = diag(p_{0→i}) S_in + Σ_{j≤i} (p_{j→i} ⊙ k_j) e_jᵀ，取 i=C 得到 S_out。
    #   p_{j→i} ⊙ k_j 是向量逐元素乘，对应文章中的公式写成矩阵乘法是 diag(p_{j→i}) k_j
    # o_i = S_inᵀ (p_{0→i} ⊙ q_i) + Σ_{j≤i} [q_iᵀ (p_{j→i} ⊙ k_j)] e_j。
    #   论文的 o_i 是列向量，代码按行存放 o_iᵀ，因此计算 q_iᵀ S_i。
    # 将 D_i 的展开式代入 e_i，块内一起求解以下单位下三角方程。
    # e_i + β_i Σ_{j<i} [k_iᵀ (p_{j→i} ⊙ k_j)] e_j = β_i [v_i - S_inᵀ (p_{0→i} ⊙ k_i)]。
    def forward(self, x, attention_mask, cache):
        length = x.shape[1]
        valid = attention_mask[:, -length:]
        all_valid = length > 1 and bool(valid.all())
        # 对应下面 update_conv_state，只保留最近 history_size = max(1, K - 1) 个位置的定长滚动窗口（不会随序列增长）。
        history = cache.get_conv_state(self.layer_idx) if cache is not None else None
        # state 对应论文里的 S 状态，布局为 (batch, heads, head_dim, head_dim)
        # 对应下面 update_recurrent_state，每次更新覆盖数据，尺寸固定。
        state = cache.get_recurrent_state(self.layer_idx) if cache is not None else None
        # 这里有个优化。先参考计算过程的公式
        # - 计算状态: S_i = diag(p_{0→i}) S_in + Σ_{j≤i} (p_{j→i} ⊙ k_j) e_jᵀ
        # - 对 e 做三角求解: e_i + β_i Σ_{j<i} [k_iᵀ (p_{j→i} ⊙ k_j)] e_j = β_i [v_i - S_inᵀ (p_{0→i} ⊙ k_i)]
        # 这里可以先不管 S_in，提前并行计算 diag(p_{0→i})、严格下三角系数阵 H_γ（元素为 β_i k_iᵀ (p_{j→i} ⊙ k_j)，j < i）以及 U_γ、W_γ，最后再递推代入 S_in。
        # tile_size 决定长序列推理（无梯度）时一次做 Q/K/V 投影与短卷积的序列分段长度，比 group 更大是为了减少算子启动次数，同时控制长序列 prefill 的峰值显存。
        tile_size = (
            self._groups_per_prefill_tile * self._chunks_per_group * self._chunk_size
        )
        if length <= tile_size or torch.is_grad_enabled():
            output, history, state = self._forward_tile(
                x, valid, history, state, all_valid
            )
        else:
            # 推理时按段投影并卷积，每段覆盖整数个递推组。只保留输出、下一段所需的卷积历史和递推状态。
            for start in range(0, length, tile_size):
                end = min(start + tile_size, length)
                # 这里就是按tile分发计算
                tile, history, state = self._forward_tile(
                    x[:, start:end],
                    valid[:, start:end],
                    history,
                    state,
                    all_valid,
                )
                if start == 0:
                    output = tile.new_empty(x.shape)
                output[:, start:end] = tile

        if cache is not None:
            cache.update_conv_state(
                history, self.layer_idx, conv_kernel_size=history.shape[-1]
            )
            cache.update_recurrent_state(state, self.layer_idx)
        return output

    def _forward_tile(self, x, valid, history, state, all_valid):
        batch, length, width = x.shape
        qkv = self.qkv(x)
        # 每个头一个写入强度 β，每个 Key 分量一个保留率 α。沿 Value 维广播 α 即可逐行衰减 S。
        # log α_t = -exp(log_rate) · softplus(forget(x_t))，β_t = sigmoid(write(x_t))。
        # α_t: KDA 的逐 Key 通道衰减采用 Mamba2/GDN 的公式（log α = −exp(A_log) · softplus(f + dt_bias)），而非原版 GLA 的 logsigmoid/τ 公式。
        #   在对数空间（log 域）计算累计衰减，避免连乘下溢。
        # β_t: 每头一个标量的写入强度 / Delta 更新步长（学习率），同 DeltaNet。
        shape = (batch, length, self.heads, self.dim)
        log_decay = (
            -F.softplus(self.forget(x).reshape(shape).float())
            * self.log_rate.float().exp()
        )
        beta = self.write(x).float().sigmoid().unsqueeze(-1)
        if history is None:
            # 通常只存下次还会用到的 K−1 项。K=1 时保留一个槽位供 DynamicCache 标记状态已初始化。
            # 布局 (B, 3*width, history_size)，其中 history_size = max(1, K - 1)
            history = qkv.new_zeros(
                batch, 3 * width, max(1, self.conv.kernel_size[0] - 1)
            )
        if state is None:
            state = x.new_zeros(
                batch, self.heads, self.dim, self.dim, dtype=torch.float32
            )

        # 短卷积，让每个位置的 Q/K/V 融合局部窗口内前 K−1 个 token 的信息，而不只依赖当前单个 token
        filtered, history = self._short_convolution(qkv, valid, history, all_valid)
        # 完了再进激活函数
        qkv_by_head = F.silu(filtered.float()).reshape(
            batch, length, 3, self.heads, self.dim
        )
        # permute(2, 0, 3, 1, 4)   # (B,L,3,H,D) → (3,B,H,L,D)
        # unbind(0)                # 沿 dim-0 切成 3 个 (B,H,L,D) 张量（QKV）
        q, k, v = qkv_by_head.permute(2, 0, 3, 1, 4).unbind(0)
        # 每个头用 z / √(Σ z² + ε) 归一化 Q、K，再给 Query 乘 1/√d。
        q = (
            q
            * torch.rsqrt(q.square().sum(-1, keepdim=True) + self.qk_eps)
            * self.dim**-0.5
        )
        k = k * torch.rsqrt(k.square().sum(-1, keepdim=True) + self.qk_eps)
        # PAD 取 log α_t = 0、β_t = 0，因此 D_t = S_{t-1}、e_t = 0。
        pad = ~valid[:, None, :, None]
        # log_decay 的布局 (B, length, heads, dim) -> (B, heads, length, dim)
        log_decay = log_decay.transpose(1, 2).masked_fill(pad, 0)
        #  beta 的布局 (B, length, heads, 1) -> (B, heads, length, 1)
        beta = beta.transpose(1, 2).masked_fill(pad, 0)

        outputs = []
        # 即使线性投影在 AMP 下，块内衰减、三角求解和状态更新也按 FP32 计算。
        with torch.autocast(device_type=x.device.type, enabled=False):
            start = 0
            chunk_size = self._chunk_size
            # 块间按组依次递推（组内多块做树形并行扫描）
            while start < length:
                # 树形合并每次取 2 的幂个完整块，最后不足 C 个 token 时单独作为一块。
                full_chunks = min(
                    self._chunks_per_group, (length - start) // chunk_size
                )
                count = 1 << (max(1, full_chunks).bit_length() - 1)
                end = min(start + count * chunk_size, length)
                group = (t[..., start:end, :] for t in (q, k, v, log_decay, beta))
                output, state = self._chunk_group(*group, state, count)
                outputs.append(output)
                start = end

        # 式 (10) 逐头按 Value 维做 RMSNorm 并拼接。y_t = W_out [Concat_h RMSNorm(o_t^h) ⊙ sigmoid(gate(x_t))]。
        heads = self.norm(torch.cat(outputs, dim=2).transpose(1, 2))
        gated = heads.flatten(2) * self.gate(x).float().sigmoid()
        return self.out(gated.to(qkv.dtype)) * valid.unsqueeze(-1), history, state


class MultiHeadLatentAttention(nn.Module):
    """NoPE MLA。缓存每个位置的一份潜向量和各头共享的 Key 分量。"""

    _decode_query_block = 128

    def __init__(self, config, layer_idx):
        super().__init__()
        width = config.hidden_size
        self.heads = config.num_attention_heads
        self.dim = width // self.heads
        self.rank = config.mla_kv_rank
        self.shared_dim = config.mla_shared_dim
        self.layer_idx = layer_idx
        self.q = nn.Linear(width, self.heads * (self.dim + self.shared_dim), bias=False)
        self.down = nn.Linear(width, self.rank + self.shared_dim, bias=False)
        self.norm = nn.RMSNorm(self.rank, eps=config.rms_norm_eps)
        self.up = nn.Linear(self.rank, self.heads * 2 * self.dim, bias=False)
        self.out = nn.Linear(width, width, bias=False)

    def _prefill(self, q, latent, shared, mask):
        # latent 布局 (B, 1, total, rank), shared 布局 (B, 1, total, shared_dim)
        # q 布局 (B, heads, total, dim + shared_dim)
        # prefill时 total == length
        batch, _, length, _ = q.shape
        # 每头从潜向量投影出 [K_h; V_h]，再将共享分量拼到 K_h 的末尾。
        kv = (
            self.up(latent.squeeze(1))
            .reshape(batch, length, self.heads, 2 * self.dim)
            .transpose(1, 2)
        )
        # 计算时升维回来，然后分割成K和V矩阵。最终布局都是 (B, heads, total, dim)
        key, value = kv.chunk(2, dim=-1)
        key = torch.cat((key, shared.expand(-1, self.heads, -1, -1)), dim=-1)
        # 将 V 补零到 Q/K 的头维，让 SDPA 能选择融合内核。缩放仍是 1/√(dim+shared_dim)，读出取回原 Value 维。
        value = F.pad(value, (0, self.shared_dim))
        if mask.all():
            # scaled_dot_product_attention 是PyTorch标准注意力的封装，在条件允许时，会使用FlashAttention计算。
            # 最后取回每头的dim维即可,最终返回布局 (B, heads, total, dim)
            return F.scaled_dot_product_attention(q, key, value, is_causal=True)[
                ..., : self.dim
            ]

        # NoPE 的因果约束只依赖位置先后。移除 PAD 后保留有效 token 的顺序，仍可使用因果 SDPA。
        outputs = []
        for q_row, k_row, v_row, valid in zip(
            q.split(1), key.split(1), value.split(1), mask, strict=True
        ):
            # bool类型的掩码转换成True值下标，以便下面子集筛选
            indices = valid.nonzero(as_tuple=True)[0]
            # scaled_dot_product_attention 是PyTorch标准注意力的封装，在条件允许时，会使用FlashAttention计算。
            # 同样最后取回每头的dim维即可
            active = F.scaled_dot_product_attention(
                q_row.index_select(-2, indices),
                k_row.index_select(-2, indices),
                v_row.index_select(-2, indices),
                is_causal=True,
            )[..., : self.dim]
            # active 的布局是 (1, heads, len(indices), dim)，先在同设备上创建全零张量，再按索引拷回有效位置
            outputs.append(
                active.new_zeros((1, self.heads, length, self.dim)).index_copy(
                    -2, indices, active
                )
            )

        # 最终把多组 (1, heads, total, dim) 合并回 (B, heads, total, dim)
        return torch.cat(outputs, dim=0)

    def _read_latent(self, q, latent, shared, mask):
        # latent 布局 (B, 1, total, rank), shared 布局 (B, 1, total, shared_dim)
        # q 布局 (B, heads, length, dim + shared_dim)
        batch, _, length, _ = q.shape
        total = latent.shape[-2]
        # up 的每个头依次存 W_K、W_V。qᵀ(W_K c) = (qᵀW_K)c。
        # 这里拆开方便后面各自计算时通过结合律优化显存消耗
        key_weight, value_weight = self.up.weight.reshape(
            self.heads, 2, self.dim, self.rank
        ).unbind(dim=1)
        # local_q 布局 (B, heads, length, dim), shared_q 布局 (B, heads, length, shared_dim)
        local_q, shared_q = q.split((self.dim, self.shared_dim), dim=-1)
        # latent_q 布局 (B, heads, length, rank)
        latent_q = local_q @ key_weight
        # 将头和 Query 位置合在同一维，多个头直接读同一份潜向量，保留原缩放 1/√(dim+shared_dim)。
        latent = latent.squeeze(1)  # 布局变为 (B, total, rank)
        shared = shared.squeeze(1)  # 布局变为 (B, total, shared_dim)
        scale = q.shape[-1] ** -0.5  # 这个操作就是对最后一维做 1/√(dim+shared_dim)

        # total是所有的token数，positions -> [0, 1, 2, ..., total - 1]
        positions = torch.arange(total, device=q.device)
        outputs = []
        # 单 token 解码只读一个 Query。续接多 token 时，按 Query 分段限制临时分数矩阵的大小。
        # 按 _decode_query_block 分块并行计算
        for start in range(0, length, self._decode_query_block):
            end = min(length, start + self._decode_query_block)
            q_latent = latent_q[:, :, start:end].flatten(
                1, 2
            )  # 把 head 和 length(end-start) 维度合并，以方便后面计算
            q_shared = shared_q[:, :, start:end].flatten(
                1, 2
            )  # 把 head 和 length(end-start) 维度合并，以方便后面计算
            # MLA中的 Q @ 低秩K + Q @ 共享K。
            scores = (q_latent @ latent.transpose(-1, -2)).float() + (
                q_shared @ shared.transpose(-1, -2)
            ).float()
            scores = scores.reshape(batch, self.heads, end - start, total) * scale
            # 本次 Query 对齐历史末尾，位置 i 可读到 i 自己和之前的所有有效 Key。
            # 取当前计算块的位置序列，设 S = total - length，则 current -> [S + start, S + start + 1, ..., S + end - 1]
            current = positions[total - length + start : total - length + end]
            # current[:, None] 把 current 排成一列 [[S + start], [S + start + 1], ..., [S + end - 1]]
            # positions <= current[:, None] 通过广播比较生成 (end - start, total) 因果掩码，再经 [None, None, :, :] 变为 (1, 1, end - start, total)
            # 传入的mask布局为 (B, total), 然后变为 (B, 1, 1, total) 后和上面与操作，去除padding
            # 最终 allowed 布局为 (B, 1, end - start, total)
            allowed = (positions <= current[:, None])[None, None, :, :] & mask[
                :, None, None, :
            ]
            # 屏蔽位置分数取最小
            scores = scores.masked_fill(~allowed, torch.finfo(scores.dtype).min)
            # softmax 归一化得到注意力权重。屏蔽位置经 softmax 后不严格为 0，需要再置零一次，最后转回 latent 的 dtype。
            weights = scores.softmax(-1).masked_fill(~allowed, 0).to(latent.dtype)
            # 把头和 Query 位置合并成一维后对潜向量加权求和，再拆回 (B, heads, end - start, rank) 的上下文。
            # weights.flatten(1, 2) 后布局是 (B, heads * (end - start), total)
            # V = C W_Vᵀ。这里先聚合潜向量，再投影一次：Σ_j a_j(W_V c_j) = W_V (Σ_j a_j c_j)，省掉了为每个历史 token 单独重建 Value 的计算。
            context = (weights.flatten(1, 2) @ latent).reshape(
                batch, self.heads, end - start, self.rank
            )
            # 右乘 W_Vᵀ 把低秩上下文映射回每个头的 dim 维输出。
            outputs.append(context @ value_weight.transpose(-1, -2))
        # 各分块的输出沿 Query 维度拼接，还原 (B, heads, length, dim)。
        return torch.cat(outputs, dim=-2)

    def forward(self, x, attention_mask, cache):
        batch, length, width = x.shape
        # 同样，先 (B, length, heads, dim + shared_dim) → (B, heads, length, dim + shared_dim)，方便后面每头单独计算
        q = self.q(x).reshape(batch, length, self.heads, -1).transpose(1, 2)
        # W_down·x 切成潜向量和共享 Key。c=RMSNorm(潜向量)，s 是所有头共用且不做位置旋转的 Key。
        latent, shared = self.down(x).split((self.rank, self.shared_dim), dim=-1)
        # RMS 的平方和用 FP32 计算，缓存按投影的 dtype 存放。添加的单头维度供所有头共享。
        latent = self.norm(latent.float()).to(latent.dtype).unsqueeze(1)
        shared = shared.unsqueeze(1)
        # 此时（写入缓存前）latent 布局 (B, 1, length, rank)，shared 布局 (B, 1, length, shared_dim)
        # rank 默认值 2*dim，shared_dim 默认值 dim // 2
        if cache is not None:
            # 每个位置缓存一份潜向量和共享 Key，共 rank + shared_dim 个元素。
            latent, shared = cache.update(latent, shared, self.layer_idx)
        total = latent.shape[2]
        # total 是到目前为止所有的token数，length 是本次token数
        if total == length:
            heads = self._prefill(q, latent, shared, attention_mask)
        else:
            heads = self._read_latent(q, latent, shared, attention_mask)
        # 还原成输入的布局
        heads = heads.transpose(1, 2).reshape(batch, length, width)
        # 最终输出还是要乘上掩码把 PAD 位置的输出置零，避免污染后续层的统计量。
        return self.out(heads) * attention_mask[:, -length:, None]


class HybridBlock(nn.Module):
    def __init__(self, config, layer_idx):
        super().__init__()
        attention = {
            "linear_attention": KimiLinearDeltaAttention,
            "full_attention": MultiHeadLatentAttention,
        }
        self.attention = attention[config.layer_types[layer_idx]](config, layer_idx)
        self.attn_norm = nn.RMSNorm(config.hidden_size, eps=config.rms_norm_eps)
        self.ffn_norm = nn.RMSNorm(config.hidden_size, eps=config.rms_norm_eps)
        self.dense = config.dense_ffn
        if self.dense:
            self.mlp = LlamaMLP(config)
        else:
            self.router = MixtralTopKRouter(config)
            self.experts = MixtralExperts(config)

    def forward(self, x, mask, cache):
        x = x + self.attention(self.attn_norm(x), mask, cache)
        h = self.ffn_norm(x)
        if self.dense:
            return x + self.mlp(h), None
        # 沿用基线的 Top-k 路由与专家。保留所有专家的 logits 供训练端计算相同的辅助损失。
        flat = h.flatten(0, 1)
        logits, weights, indices = self.router(flat)

        # 仍然是 [B*T, hidden] 的布局，经专家后恢复为 [B, T, hidden] ，然后加残差连接后输出。
        # 同时输出专家路由的 logits
        return x + self.experts(flat, indices, weights).reshape_as(x), logits


class HybridForCausalLM(PreTrainedModel, GenerationMixin):
    config_class = HybridConfig
    _tied_weights_keys = {"lm_head.weight": "embed_tokens.weight"}

    def __init__(self, config):
        super().__init__(config)
        if config.tie_word_embeddings:
            # 词表投影与输入嵌入共享同一参数。保存一份即可，Trainer 续训时会重新绑定。
            self._keys_to_ignore_on_save = ["lm_head.weight"]
        self.embed_tokens = nn.Embedding(
            config.vocab_size, config.hidden_size, config.pad_token_id
        )
        # 使用自定义的HybridBlock初始化层
        self.layers = nn.ModuleList(
            HybridBlock(config, i) for i in range(config.num_hidden_layers)
        )
        self.norm = nn.RMSNorm(config.hidden_size, eps=config.rms_norm_eps)
        self.lm_head = nn.Linear(config.hidden_size, config.vocab_size, bias=False)
        self.post_init()

    # post_init() → _init_weights(module) : 所有的子模块都会被传入执行一次
    def _init_weights(self, module):
        super()._init_weights(module)
        # 这两种 Mixtral 模块把多个权重放在裸 Parameter 中，使用与基线相同的初始化。
        if isinstance(module, MixtralExperts):
            # 这里和之前的流程略有不同，只配置了一个合并矩阵 gate_up_proj。因为 gate 和 up 的输入都是 x，实际计算时 gate 和 up 可以通过以下方式得出
            # gate, up = nn.functional.linear(x, gate_up_proj[expert_idx]).chunk(2, dim=-1)
            # y = nn.functional.linear(act_fn(gate) * up, down_proj[expert_idx])
            nn.init.normal_(module.gate_up_proj, std=self.config.initializer_range)
            nn.init.normal_(module.down_proj, std=self.config.initializer_range)
        elif isinstance(module, MixtralTopKRouter):
            # 路由只有一组权重
            nn.init.normal_(module.weight, std=self.config.initializer_range)
        elif isinstance(module, KimiLinearDeltaAttention):
            # 在零输入下让各通道从不同的衰减速度开始。A 均匀取样，dt 在对数尺度取样。
            module.log_rate.copy_(
                torch.empty_like(module.log_rate)
                .uniform_(*self.config.kda_rate_range)
                .log()
            )
            bias = module.forget[-1].bias
            lo, hi = self.config.kda_dt_range
            dt = torch.empty_like(bias).uniform_(math.log(lo), math.log(hi)).exp()
            bias.copy_(
                dt + torch.log(-torch.expm1(-dt))
            )  # softplus 的反函数，使 softplus(bias)=dt

    def forward(
        self,
        input_ids,
        attention_mask=None,
        labels=None,
        cache=None,
        use_cache=None,
        logits_to_keep=0,
        num_items_in_batch=None,
        output_router_logits=False,
        **kwargs,
    ):
        x = self.embed_tokens(input_ids)
        if use_cache is None:
            use_cache = self.config.use_cache and not self.training and labels is None
        if use_cache and cache is None:
            cache = DynamicCache(config=self.config)
        # DynamicCache 从第一个 MLA 层读取已处理长度。KDA 的状态矩阵不含时间轴。
        past = cache.get_seq_length() if cache is not None else 0
        batch, length = input_ids.shape
        if attention_mask is None:
            attention_mask = input_ids.new_ones((batch, past + length))
        mask = attention_mask.bool()
        if mask.shape != (batch, past + length):
            raise ValueError("attention_mask 应覆盖历史和当前 token")
        router_logits = []
        for layer in self.layers:
            x, routes = layer(x, mask, cache)
            if routes is not None and (labels is not None or output_router_logits):
                router_logits.append(routes)
        positions = (
            slice(-logits_to_keep, None)
            if isinstance(logits_to_keep, int)
            else logits_to_keep
        )
        logits = self.lm_head(self.norm(x[:, positions]))
        aux = loss = None
        if router_logits:
            # M 是所有 MoE 层合计的非 PAD 位置总数。f_e=专家 e 入选 Top-k 的次数/M，p̄_e 是其平均路由概率。
            # 辅助损失 A_i=E·Σ_e(f_e·p̄_e)。路由均衡时 A_i=k，默认 E=8、k=2，乘系数 0.0005 后为 0.001。
            # load_balancing_loss_func 是 transformers 库的内置实现
            aux = load_balancing_loss_func(
                tuple(router_logits),
                self.config.num_local_experts,
                self.config.num_experts_per_tok,
                # 同样只需要关注本次新增的 length 个 token 即可。
                mask[:, -length:],
            )
        if labels is not None:
            # 位置 t 的 logits 预测标签 t+1。loss_function 完成移位并忽略 -100，得到交叉熵 C_i/N。
            # N 是 Trainer 传入的整个累积窗口的监督 token 数；独立调用时默认用本批的有效数 n_i。
            loss = self.loss_function(
                logits,
                labels,
                self.config.vocab_size,
                num_items_in_batch=num_items_in_batch,
            )
            if aux is not None:
                # 本批的总贡献为 (C_i + λ·n_i·A_i)/N。两批各有 2 和 6 个目标时，辅助损失权重为 1/4 和 3/4。
                weight = (
                    1
                    if num_items_in_batch is None
                    else labels[:, 1:].ne(-100).sum() / num_items_in_batch
                )
                loss = loss + self.config.router_aux_loss_coef * aux * weight
        return MoeCausalLMOutputWithPast(
            logits=logits,
            loss=loss,
            aux_loss=aux,
            cache=cache,
            router_logits=(
                tuple(router_logits) if output_router_logits and router_logits else None
            ),
        )


# 每次启动脚本都注册类型。预训练导出的 config.json 在 SFT、续训和生成进程中都能还原手写模型。
AutoConfig.register(HybridConfig.model_type, HybridConfig)
AutoModelForCausalLM.register(HybridConfig, HybridForCausalLM)


# ==================== 模型结构 ====================
def new_model(tokenizer, width=None, dense=None):
    param = LLM_TRAIN_SETTINGS.param
    width = param.hidden_size if width is None else width
    dense = not param.use_moe if dense is None else dense
    ffn_width = param.intermediate_size
    if ffn_width is None:
        if param.ffn_multiplier <= 0 or param.ffn_multiple_of <= 0:
            raise ValueError("自动计算 FFN 宽度时，倍率与对齐倍数必须为正数")
        ffn_width = (
            math.ceil(width * param.ffn_multiplier / param.ffn_multiple_of)
            * param.ffn_multiple_of
        )
    if param.num_hidden_layers <= 0 or ffn_width <= 0:
        raise ValueError("层数与 FFN 中间宽度必须为正数")
    # 稠密层让每个 token 经过同一个前馈网络。Mixtral 每层配置 E 个前馈网络（专家），默认 E=8。
    # 对单个 token 的向量 x，路由概率 p=softmax(W_router x)，取概率最大的 k 个专家组成集合 S，默认 k=2。
    # 层内的前馈输出为 Σ[e∈S] p_e·FFN_e(x) / Σ[j∈S] p_j，入选专家的权重之和为 1。
    if not dense and not 1 <= param.moe_num_experts_per_tok <= param.moe_num_experts:
        raise ValueError("每个 token 激活的专家数应在 1 与总专家数之间")
    config = HybridConfig(
        # 词表大小 V 直接取自 tokenizer。布局为 [B,T] 的 token ID 查表后得到 [B,T,H]，
        # B 是 batch 大小，T 是当前序列长度。这些向量依次经过 num_hidden_layers 个 Decoder Block。
        vocab_size=len(tokenizer),
        hidden_size=width,
        num_hidden_layers=param.num_hidden_layers,
        # 稠密 FFN 和单个专家都使用 SwiGLU，FFN(x)=W_down(SiLU(W_gate x) ⊙ (W_up x))。
        # ⊙ 表示逐元素乘法。gate 和 up 的输出宽度按原脚本取 64·⌈πH/64⌉，默认 2432，down 再投影回 H。
        intermediate_size=ffn_width,
        dense_ffn=dense,
        num_local_experts=param.moe_num_experts,
        num_experts_per_tok=param.moe_num_experts_per_tok,
        router_aux_loss_coef=param.router_aux_loss_coef,
        # H 维隐藏向量分给 N 个头，每头 d=H/N 维。KDA 按头维护状态，MLA 从共享潜向量展开各头的 Key 和 Value。
        num_attention_heads=param.num_attention_heads,
        mla_kv_rank=param.mla_kv_rank,
        mla_shared_dim=param.mla_shared_dim,
        kda_conv_kernel_size=param.kda_conv_kernel_size,
        kda_qk_eps=param.kda_qk_eps,
        kda_rate_range=param.kda_rate_range,
        kda_dt_range=param.kda_dt_range,
        # tie_word_embeddings 让输入词表矩阵 E_tok 同时承担输出投影。最终隐藏向量 h 的词表分数为 E_tok·h。
        tie_word_embeddings=param.tie_word_embeddings,
        # 每个 Block 先做 u=x+Attention(RMSNorm(x))，再做 y=u+FFN(RMSNorm(u))，MoE 使用上面的专家加权输出。
        # RMSNorm(x)=g⊙x/√(mean(x²)+ε)，均值沿隐藏维度计算，g 可学习，ε 取 rms_norm_eps。
        rms_norm_eps=param.rms_norm_eps,
        max_position_embeddings=param.max_position_embeddings,
        # 数据编码、模型和生成器共用起始符 BOS、结束符 EOS 和补齐符 PAD 的 ID。
        bos_token_id=tokenizer.bos_token_id,
        eos_token_id=tokenizer.eos_token_id,
        pad_token_id=tokenizer.pad_token_id,
    )
    return HybridForCausalLM(config)


def load_model(path, *, resume=False, **kwargs):
    # 在读取权重前核对模型类型，防止训练或生成时误用其他架构的目录。
    config = AutoConfig.from_pretrained(path)
    if not isinstance(config, HybridConfig):
        raise ValueError(
            f"{path} 的模型类型为 {config.model_type}，本脚本需要 {HybridConfig.model_type}"
        )
    if resume:
        # train(resume_from_checkpoint=...) 会同时恢复权重与优化器，这里只按检查点的结构和精度建模。
        model = AutoModelForCausalLM.from_config(config)
        if (Path(path) / "generation_config.json").is_file():
            model.generation_config = GenerationConfig.from_pretrained(path)
        return model
    return HybridForCausalLM.from_pretrained(path, config=config, **kwargs)


# ==================== 对话模板与训练样本 ====================
def assistant_template(tokenizer):
    # SFT 需要两份位置对齐的信息，一份记录模型读到的 token，另一份标出哪些位置参与回答的交叉熵。
    # tokenizer 借助 Jinja 的 generation 区间生成第二份信息，模板已经标出区间时直接沿用。
    template = tokenizer.get_chat_template()
    if "{% generation" in template or "{%- generation" in template:
        return template
    # 给文章使用的 MiniMind 模板标出回答范围，保留角色前缀、思考内容、工具调用和结束符的原有排版。
    assistant = '{%- elif message.role == "assistant" %}'
    header = r"'<|im_start|>' + message.role + '\n<think>\n'"
    tool_branch = '{%- elif message.role == "tool" %}'
    if any(template.count(marker) != 1 for marker in (assistant, header, tool_branch)):
        raise ValueError("SFT 需要文章的 MiniMind 模板，或带有 {% generation %} 的模板")
    # 在 assistant 角色前缀之后打开区间，在其结束符和换行之后关闭。用户正文即使引用了
    # 相同的角色标记，也仍由 user 分支渲染。三个替换只调整模板边界，渲染出的对话文本保持一致。
    start = assistant + r"{{- '<|im_start|>assistant\n' }}{% generation %}"
    return (
        template.replace(assistant, start)
        .replace(header, r"'<think>\n'")
        .replace(tool_branch, "{%- endgeneration %}" + tool_branch)
    )


def encode_chat(sample, tokenizer, template, max_length):
    messages = sample["conversations"]
    tools = None
    for message in messages:
        # system 中的 tools 是可用工具的定义，要作为整段对话的模板参数传入。
        # assistant 的 tool_calls 是该轮实际发出的调用，留在消息里。兼容语料将两者存成 JSON 字符串的写法。
        if message["role"] == "system" and message.get("tools"):
            tools = message["tools"]
            if isinstance(tools, str):
                tools = json.loads(tools)
        if isinstance(message.get("tool_calls"), str) and message["tool_calls"]:
            message["tool_calls"] = json.loads(message["tool_calls"])
    # 一次渲染并编码完整对话。input_ids 和 assistant_masks 经同一次截断后逐位置对应。
    chat = tokenizer.apply_chat_template(
        messages,
        tools=tools,
        chat_template=template,
        return_dict=True,
        return_assistant_tokens_mask=True,
        truncation=True,
        max_length=max_length,
    )
    ids = chat["input_ids"]
    # input_ids 保留问题、角色前缀和工具返回值，让后面的回答可以关注它们。labels 在这些位置填 -100，
    # 交叉熵会忽略它们。MiniMind 模板标出的思考内容、回答、工具调用和回答结束符均保留真实 ID。
    return ids, [
        t if active else -100
        for t, active in zip(ids, chat["assistant_masks"], strict=True)
    ]


def training_data(path, stage, max_length, tokenizer):
    # 按 JSONL 行读取，工具定义和调用参数可以是 JSON 字符串或嵌套对象。
    rows = load_dataset("text", data_files=path, split="train")
    template = assistant_template(tokenizer) if stage == "sft" else None

    def encode(batch):
        # 此处的 batch 是 Datasets 一次送来预处理的一批文本行。训练时如何组 batch 由 Trainer 决定。
        samples = [json.loads(line) for line in batch["text"]]
        if template is None:
            # 预留首尾两个位置，手工加一次 BOS 和 EOS。这样长文截断后仍有结束符可学。
            bodies = tokenizer(
                [s["text"] for s in samples],
                add_special_tokens=False,
                truncation=True,
                max_length=max_length - 2,
            )["input_ids"]
            ids = [
                [tokenizer.bos_token_id, *body, tokenizer.eos_token_id]
                for body in bodies
            ]
            # 例如输入 [BOS, 我, 来, EOS]（假定每个字各占一个 token），标签是 [-100, 我, 来, EOS]。
            # 模型内部把 logits 的第 t 个位置与第 t+1 个标签对齐，实际预测为 BOS→我、我→来、来→EOS。
            return {"input_ids": ids, "labels": [[-100, *seq[1:]] for seq in ids]}
        inputs, labels = [], []
        for sample in samples:
            ids, targets = encode_chat(sample, tokenizer, template, max_length)
            # 第 0 个标签没有对应的前一位置。只保留移位后至少有一个监督目标的对话。
            if any(t != -100 for t in targets[1:]):  # 长提示词可能把所有回答截掉
                inputs.append(ids)
                labels.append(targets)
        return {"input_ids": inputs, "labels": labels}

    # map 把原始行转换为变长的 input_ids 和 labels 两列。补齐推迟到组训练 batch 时进行。
    data = rows.map(encode, batched=True, remove_columns=rows.column_names)
    if not len(data):
        raise ValueError("没有可训练的 token，请检查数据和 --max-length")
    return data


# ==================== 训练与检查点 ====================
def train(args):
    train_config = LLM_TRAIN_SETTINGS.train
    # 1. 确定训练起点。--resume 读取本阶段输出目录中编号最大的 checkpoint-*。
    # 新一轮 SFT 默认从 out/pretrain 的模型权重开始，使用自己的优化器和学习率进度。
    output = Path(args.output)
    checkpoint = (
        get_last_checkpoint(str(output)) if args.resume and output.is_dir() else None
    )
    if args.resume and not checkpoint:
        raise ValueError(f"{output} 中没有可恢复的 Trainer 检查点")
    if not args.resume and output.exists() and any(output.iterdir()):
        raise ValueError(f"{output} 已有文件，请指定新的 --output 或使用 --resume")
    source = checkpoint or args.model
    # 加载权重时同时从其目录读取 tokenizer，保证相同的 ID 仍对应原来的词表项。
    # 从头预训练时由 --tokenizer 提供词表。向右补齐可保持每条输入和标签的起始位置对齐。
    tokenizer = AutoTokenizer.from_pretrained(
        source or args.tokenizer, padding_side="right"
    )
    if None in (tokenizer.bos_token_id, tokenizer.eos_token_id, tokenizer.pad_token_id):
        raise ValueError("tokenizer 需要定义 BOS、EOS 和 PAD")
    # 2. 在构造模型前设置随机种子，使相同设置下从头训练的初始权重可复现。
    set_seed(train_config.seed)
    if source:
        # 按导出目录记录的层排列和尺寸加载混合模型。
        # 续训也走这一步，随后由 Trainer 恢复优化器、调度器、步数和随机数状态。
        model = load_model(source, resume=args.resume)
    else:
        model = new_model(tokenizer, args.hidden_size, args.dense)
    if not 3 <= args.max_length <= model.config.max_position_embeddings:
        raise ValueError("--max-length 必须在 3 与模型的上下文长度之间")
    # 3. 配置一次参数更新如何取样、如何调整学习率，以及多久保存训练状态。
    options = TrainingArguments(
        output_dir=args.output,
        num_train_epochs=args.epochs,
        seed=train_config.seed,
        # 单设备一次前向/反向读 b 条样本（一个 microbatch），累积 G 次后尝试一次更新。
        # 在 W 个普通数据并行进程上，完整窗口共处理 b·G·W 条样本，最后一个窗口可能较短。
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=args.accumulation_steps,
        # 默认余弦调度无预热。S 是计划更新步数，s 是已推进步数，r=min_lr_rate。
        # η(s)=η_max·[r+(1−r)·(1+cos(πs/S))/2]。首次更新取 η_max，s=S 时得到下限 r·η_max。
        learning_rate=args.learning_rate,
        lr_scheduler_type=train_config.lr_scheduler_type,
        lr_scheduler_kwargs=train_config.lr_scheduler_kwargs,
        weight_decay=train_config.weight_decay,
        max_grad_norm=train_config.grad_clip,
        # bf16=None 时按设备能力选择混合精度。因果交叉熵仍将 logits 转成 FP32 计算。
        bf16=(
            (torch.cuda.is_available() and torch.cuda.is_bf16_supported())
            if train_config.bf16 is None
            else train_config.bf16
        ),
        # 日志和检查点间隔按 Trainer 的 global_step 计数，一个梯度累积窗口结束后计一步。
        # 默认每 125 步保存，最多保留最近两个检查点。report_to 关闭外部实验跟踪服务。
        save_steps=args.save_steps,
        save_total_limit=LLM_TRAIN_SETTINGS.save.total_limit,
        logging_steps=train_config.logging_steps,
        report_to=train_config.report_to,
        average_tokens_across_devices=True,
    )
    # 4. 准备训练集。分布式启动时让本机主进程先做预处理，其余进程随后可复用 Datasets 缓存。
    with options.main_process_first():
        data = training_data(args.data, args.stage, args.max_length, tokenizer)

    # 5. 组 batch 并运行训练循环。DataCollatorForSeq2Seq 将较短样本右侧补齐到本批最长序列的长度，
    # 输入补 PAD，labels 补 -100，attention_mask 对真实输入取 1、对补齐位置取 0。
    # Trainer 将 labels 和监督 token 总数传给模型，直接使用 forward 返回的损失做反向传播。
    trainer = Trainer(
        model=model,
        args=options,
        train_dataset=data,
        processing_class=tokenizer,
        data_collator=DataCollatorForSeq2Seq(tokenizer),
    )
    # Trainer 对各 microbatch 做前向和反向传播并累积梯度，在更新前裁剪所有参数的总梯度范数。
    # 阈值 c=grad_clip，启用裁剪时相当于 g ← g·min(1, c/‖g‖₂)（g 非零，忽略数值保护项）。
    # AdamW 对需要衰减的参数按 θ ← (1−η·weight_decay)θ − η·m̂/(√v̂+ε_opt) 更新。
    # m̂、v̂ 是裁剪后梯度的一阶矩和二阶原始矩经偏差修正后的估计。随后推进学习率并清空梯度。
    trainer.train(resume_from_checkpoint=checkpoint)
    # 6. 导出供下一阶段或推理加载的模型、配置和 tokenizer（兼容旧训练检查点将缓存默认值保存为 False 的情况）。
    model.config.use_cache = True
    trainer.save_model()


# ==================== 自回归推理 ====================
@torch.inference_mode()  # 整个生成过程无需记录用于反向传播的计算图
def generate(args):
    sampling = LLM_TRAIN_SETTINGS.generate
    # 1. 从同一导出目录读取词表、模型配置和权重，按权重配置选择 dtype。eval() 切换到推理模式。
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = load_model(args.model, dtype="auto")
    device = sampling.device or ("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device).eval()
    if args.raw:
        # 原文续写按预训练的输入格式，从 BOS 和提示正文开始，末尾留给模型继续写。
        ids = [
            tokenizer.bos_token_id,
            *tokenizer.encode(args.prompt, add_special_tokens=False),
        ]
    else:
        # 对话按 SFT 时的模板组织。add_generation_prompt=True 在用户消息之后补上助手的开头，
        # MiniMind 模板默认还会填入空思考块，接下来采样的第一个 token 就从这个位置续写。
        ids = tokenizer.apply_chat_template(
            [{"role": "user", "content": args.prompt}],
            add_generation_prompt=True,
            return_dict=False,
        )
    # 2. 单条提示组成布局为 [1,P] 的输入，P 包含角色标记等特殊 token。
    # --max-new-tokens 只计新增 token，模型的上下文上限要用 P 加上这个数来检查。
    inputs = torch.tensor([ids], device=model.device)
    if len(ids) + args.max_new_tokens > model.config.max_position_embeddings:
        raise ValueError("提示词与 --max-new-tokens 之和超过模型的上下文长度")
    # 3. 首次前向读入 P 个 token（prefill）。KDA 保留卷积窗口和状态矩阵，MLA 按位置保存潜向量与共享 Key。
    # 此后每步只输入刚生成的 token，各层基于自己的缓存计算这个新位置。
    # 单个未补齐的提示可用全 1 的 attention_mask，模型内部仍使用因果掩码。
    # 采样时，设最后一个位置的词表分数是 z，温度 τ 将概率调整为 softmax(z/τ)。
    # 若生成配置启用了 Top-k，会先限制候选集合。Top-p 再按剩余概率从高到低保留
    # 累计达到 top_p 的最短前缀，重新归一化后随机抽一个 token，遇 EOS 或用完新增长度时结束。
    sampling_args = (
        {"temperature": sampling.temperature, "top_p": sampling.top_p}
        if sampling.do_sample
        else {}
    )
    # AMP 训练导出的权重通常为 FP32。支持 BF16 的 GPU 可用 AMP 让 MLA prefill 调用融合 SDPA。
    bf16 = (
        model.device.type == "cuda"
        and model.dtype == torch.float32
        and torch.cuda.is_bf16_supported()
    )
    with torch.autocast(
        device_type=model.device.type, dtype=torch.bfloat16, enabled=bf16
    ):
        result = model.generate(
            input_ids=inputs,
            attention_mask=torch.ones_like(inputs),
            max_new_tokens=args.max_new_tokens,
            do_sample=sampling.do_sample,
            use_cache=sampling.use_cache,
            **sampling_args,
        )
    # 4. 解码器模型返回 [提示的 P 个 ID | 新生成的 ID]。取第 0 条的 P 之后部分，
    # 解码时略过 EOS 等特殊 token，终端就只显示本次生成的文本。
    print(tokenizer.decode(result[0, len(ids) :], skip_special_tokens=True))


# ==================== 命令行入口 ====================
def main():
    settings = LLM_TRAIN_SETTINGS
    output_root = Path(settings.save.dir)
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="stage", required=True)
    for stage in ("pretrain", "sft"):
        # 两个训练阶段共用优化器参数和检查点格式。阶段名同时决定样本编码方式与默认输出目录。
        p = commands.add_parser(stage)
        p.add_argument("data", help="本地 JSONL 文件或通配路径")
        p.add_argument("--output", default=str(output_root / stage))
        p.add_argument(
            "--model",
            default=str(output_root / "pretrain") if stage == "sft" else None,
            help="从已有 KDA/MLA 模型目录的权重开始新一轮训练",
        )
        if stage == "pretrain":
            # 从头训练才需要单独给出词表和网络尺寸。加载已有模型时，网络结构随权重目录的 config.json 读取。
            p.add_argument("--tokenizer", default=settings.loader.tokenizer_path)
            p.add_argument(
                "--hidden-size", type=int, default=settings.param.hidden_size
            )
            p.add_argument(
                "--dense",
                action=argparse.BooleanOptionalAction,
                default=not settings.param.use_moe,
                help="使用稠密前馈层，--no-dense 使用 MoE",
            )
        p.add_argument(
            "--max-length", type=int, default=settings.loader.data_item_max_length
        )
        p.add_argument("--epochs", type=int, default=settings.train.epochs)
        p.add_argument("--batch-size", type=int, default=settings.train.batch_size)
        p.add_argument(
            "--accumulation-steps", type=int, default=settings.train.accumulation_steps
        )
        p.add_argument(
            "--learning-rate", type=float, default=settings.train.learning_rate
        )
        p.add_argument(
            "--save-steps",
            type=int,
            default=settings.save.step_interval,
            help="按优化器更新步数保存",
        )
        p.add_argument("--resume", action="store_true")
    p = commands.add_parser("generate")
    p.add_argument("prompt")
    p.add_argument("--model", default=str(output_root / "sft"))
    p.add_argument("--raw", action="store_true", help="按原始文本续写")
    p.add_argument(
        "--max-new-tokens", type=int, default=settings.generate.max_new_tokens
    )
    args = parser.parse_args()
    # pretrain → out/pretrain → sft → out/sft，generate 默认加载最后一项。
    # 也可单独调用任一阶段，通过 --model 指定它的输入目录。
    if args.stage == "generate":
        generate(args)
    else:
        train(args)


if __name__ == "__main__":
    main()
