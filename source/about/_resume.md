---
title: About
id: 1
type: "page"
date: 2009-09-01
noad: true
---

| 欧文韬                    | TEL. 18601690140                                                |
| ------------------------- | --------------------------------------------------------------- |
| 性别： 男                 | E-Mail\(主\): [admin@owent.net](mailto:admin@owent.net)         |
| Blog: <https://owent.net> | E-Mail\(备\): [owt5008137@live.com](mailto:owt5008137@live.com) |
| Github: <https://github.com/owent> | 生日: 1990-03-15 |

# 简介

前腾讯T12专家工程师、15年+游戏研发经验（深耕游戏服务端研发，也主导多个项目的客户端服务器互通的跨平台中间件）、10年+研发团队管理经验、一直处于一线研发主力、多个项目的服务器主程序、多款上线游戏的完整研发运营经验。多次以技术负责人的职责合伙创业，有超强的抗压能力和团队组织协作能力。
长期保持对技术的热爱，并深度钻研各类前沿技术，探索在业务实践上的可能性。

> - 近期看完了大预言模型从基础原理、标准注意力、线性注意力，一路到Kimi K3注意力的论文，并手搓了标准注意力和Kimi K3注意力（KDA:MLA 3:1）的训练和推理流程代码。
> - 从0到1设计开发了 **AI Agent服务 [AICodeReviewer - AI自动化Code Review](https://github.com/atframework/AICodeReviewer/)**, 已经上线部署并帮前后端多个组件发现了 1000+ BUG。
> - 还有一个未完成的Agent项目 CoAgent：适用于游戏工程的任务派发、跨Agent协作、自动协调和跨设备任务调度方案。类似Orca，但有更复杂的Worker管理、调度和Agent执行过程中的实时协调能力。

# 项目及经历

## 社区 2021年 - 至今： Opentelemetry社区（CNCF项目）

* C++/C++ Contrib核心贡献者: Approver

## 2026年07月 - 至今：Myrion Studio(继续之前的项目，创业性质，未能融资成功)

> **追觅关闭业务线后，我们调研了之前游戏的玩家社区。在一周内收到了1万的愿望单，于是决定尝试继续重制之前的项目。**
> **以下是6个月完成的内容，玩法上除了经典模式还增加了一个战狗模式。**

* 公司服务端技术负责人
* 负责UE项目，游戏服务器解决方案研发落地以及跨平台开发支持（客户端、服务器共享模块）
  * 服务器框架和解决方案（详见下方 **[主要成果](#主要成果)** 中的 **[高性能、全异步、跨平台、去中心化游戏服务器框架](#game-server-framework)**）
  * 通用的组队、好友、聊天、分布式消息队列、分布式缓存订阅、合规服务等（详见下方 **[主要成果](#主要成果)** 中的 **[多种去中性化的分布式系统解决方案](#distributed-systems)**）
  * **交易行服务** （详见下方 **[主要成果](#主要成果)** 中的 **[P2P交易行系统](#p2p-market)**）
  * 多个业务组件包括邮件、聊天和部分服务对应的功能模块
  * 架构优化和构建系统优化
* 部分UE的基建和功能对接和优化（包括和服务间通信、种子进程方案等）
* 负责公司运维框架体系，各类IT系统管理，各类云原生环境搭建管理
* 负责公司研发环境、网络规划实施以及各类devops系统管理
* 继续维护多个项目跨平台技术构建和各类研发工具研发集成
* AI工作流尝试和优化
  * 知识库方案、提示词优化、Agent服务

## 2025年09月 — 2026年06月：游幻科技（上海）有限公司（追觅科技旗下）

* 公司服务端技术负责人
* 负责UE项目和Unity项目，多种语言生态游戏服务器解决方案研发落地
  * 游戏服务器架构建设、优化，系统方案设计和部分功能实现。（详见下方 **[主要成果](#主要成果)** 中的 **[高性能、全异步、跨平台、去中心化游戏服务器框架](#game-server-framework)**）
    * 统一RPC框架、服务发现、策略路由（RPC层类微服务的流量治理能力）和相关的监控、容灾体系。（详见下方 **[主要成果](#主要成果)** 中的 **[多种去中性化的分布式系统解决方案](#distributed-systems)**）
    * 公共组件和各类分布式系统解决方案(包括有状态对象路由系统、通用WAL模型、消息队列系统、分布式事务方案等) （详见下方 **[主要成果](#主要成果)** 中的 **[多种去中性化的分布式系统解决方案](#distributed-systems)**）
    * 多个业务模块，特别是涉及底层数据接口规范和分布式系统的复杂业务模块的架构设计和开发
    * 上云和HPA能力建设，可观测性能力建设。基于指标的动态策略控制系统。（详见下方 **[主要成果](#主要成果)** 中的 **[通用且高度可定制化的有状态服务的HPA解决方案](#stateful-hpa)**）
    * 跨平台Utility库，高性能、支持云原生、适用于支持全球化（跨地域）服务互通的通信框架，应用层框架。
    * 跨平台构建系统(兼容vcpkg但比vcpkg有更好的定制化能力和兼容性)。
    * 现代化: 支持C++14到C++26。支持大量C++17、C++20以及少量C++23+的能力下放。（比如: C++ 20协程、Text Formatting等）
    * 实现golang版本的通信和应用框架，和C++版本保持相似设计并且通信层打通。（详见下方 **[主要成果](#主要成果)** 中的 **[golang版本框架](#golang-framework)**）
  * 模板引擎和代码生器
  * 转表工具链 [xresloader][2] 和相关编辑器(UnrealEngine)支持
  * 跨平台开发支持（客户端、服务器共享模块）
  * 开发CI和CD流程优化，自动分析工具，LLM集成
    * 知识库方案、提示词优化、Agent服务
* 负责多个项目跨平台技术构建和各类研发工具研发集成
* 负责公司运维框架体系，各类IT系统管理，各类云原生环境搭建（自建K8S）管理

## 2017年09月 — 2025年08月：腾讯科技（上海）有限公司

### 灰境行者(Maple项目组) - UE - PC,搜打撤 - 服务端研发,专家工程师

* ***2025年后中途加入***
* 接入合规服务，实现部分业务功能
* 优化RPC机制，基于模板引擎优化部分RPC的使用复杂度
* 给服务端接入可观测性能力以提供各类检测和分析
* 优化服务端RPC压测机制，搭建UE代码质量分析工具流
* AI日志分析工具流程

### Dungeonborne(TGF项目组) - UE - PC,搜打撤 - 海外版本服务端核心框架和系统研发/技术主程，国内版本服务端主程

* ***2023-2024年，海外已上线，国内未上线。参与从0到1的研发流程。***
* **服务器框架和解决方案**（详见下方 **[主要成果](#主要成果)** 中的 **[高性能、全异步、跨平台、去中心化游戏服务器框架](#game-server-framework)**）
  * 包含整个服务器的协程RPC、协程任务、服务发现、策略路由、通信管理等。
  * 包含一些分布式系统的公共组件和服务，以降低业务开发时对状态管理的复杂度。（包含对象路由系统、基于WAL的一致性管理机制，订阅缓存服务、分布式事务、分布式消息队列等，详见下方 **[主要成果](#主要成果)** 中的 **[多种去中性化的分布式系统解决方案](#distributed-systems)**）
    * 指导其他成员基于WAL的一致性管理机制、分布式消息队列服务开发的组队服务、私人房间服务。
    * 基于分布式消息队列服务实现聊天服务。
    * 此项目把一些通用能力优化成通用的分布式事务协调者服务和分布式消息队列服务，之前的项目有用相似的设计和技术，但是没有完全抽象成业务无关的公共服务。
  * 集成可观测性能力，并基于可观测性能力和K8S的HPAv2设计通用的有状态服务HPA方案（详见下方 **[主要成果](#主要成果)** 中的 **[通用且高度可定制化的有状态服务的HPA解决方案](#stateful-hpa)**）
  * 部分运维流程和工具支持。
* **交易行服务**（详见下方 **[主要成果](#主要成果)** 中的 **[P2P交易行系统](#p2p-market)**）
  * 用于给游戏道具产出提供P2P交易平台，并且能自动调整市场行情和基准价格。
  * 支持多标签组合的推荐和搜索，支持个性化推荐搜索。秒级实时性。
  * 分为订单管理服务、搜索服务、商品索引服务和撮合服务。所有的服务都去中心化，包含按Slot分片、分组以及聚合、主从同步和读写分离。
  * 主导整个系统设计和实现，其中周期性动态价格结算和撮合服务由我设计方案，指导并交给其他成员执行。
* **多个业务功能服务和流程**
  * 好友服务、公会服务的基础框架流程（基于分布式事务解决方案），后续业务内容指导并交给其他成员维护。
  * 多写单读异步任务系统和邮件系统的主体框架流程和部分业务功能接入。
  * 设计并实现基本的玩家数据管理、模块管理和道具流转管理规范、赛季和数据隔离机制、技能和词条、通用随机池和礼包机制等。
  * 初版匹配服务（ELO算法），后转交给其他人后改成了TrueSkill算法。
  * 设计公共的条件检查模块和任务系统，以便统一整个项目的条件检查规范。
  * 商场系统、开放平台接入、支付系统接入、安全组件方案和接入等。
  * 排行榜组件接入（抽象统一对外API、可配置对应公司内多种排行榜系统）和全局排行榜结算服务的实现。
  * GM服务（对外提供Web API）和主体框架流程和部分业务功能接入
* 跨平台工具链，提供对服务器和客户端的构建系统（支持UBT）和依赖管理，跨平台、跨语言转表和读表解决方案。
* 设计UE和服务器共享的代码库的方案。
* 接入UE客户端的网络通信层、RPC层、配置管理（包含C++、Lua以及蓝图支持）。
* 参与UE性能优化分析和技术方案评估，主要是网络同步、种子进程。
* 工程管理、CI、CD流程优化和部分工具支持
  * 包含部分AI相关的工具：LLM API代理服务、构建分析、开发辅助工具等。

### 云观（可观测性标准和工具）OTeam - PMC(Project Management Committees,开源项目管理委员会,管理员)

参与公司级可观测性领域开源协同小组，并把一些可观测性能力融入到服务器框架中来。

### 分布式事务TDXA OTeam - PMC(Project Management Committees,开源项目管理委员会,管理员)

参与分布式事务开源协同小组，并通过实现通用分布式事务解决方案来简化业务中对一致性问题的管理和实现。

### Pix - UE - PC+手机,大乱斗 - 服务端主程

* ***2022年，未上线。参与从0到1的研发流程。***
* **服务器框架和解决方案**（详见下方 **[主要成果](#主要成果)** 中的 **[高性能、全异步、跨平台、去中心化游戏服务器框架](#game-server-framework)**）
  * 包含整个服务器的协程RPC、协程任务、服务发现、策略路由、通信管理等。
  * 包含一些分布式系统的公共组件和服务，以降低业务开发时对状态管理的复杂度。（包含对象路由系统、基于WAL的一致性管理机制，订阅缓存服务、分布式事务，详见下方 **[主要成果](#主要成果)** 中的 **[多种去中性化的分布式系统解决方案](#distributed-systems)**）
* **多个业务功能服务和流程**
    * 设计并实现基本的玩家数据管理、模块管理和道具流转管理规范机制，关卡管理、通用随机池和礼包机制等。
    * 调研和接入适用于格斗类游戏的帧同步服务解决方案。
    * 开发的组队服务、私人房间服务、匹配服务（ELO算法）聊天服务。
    * 基于WAL的一致性管理机制和分布式事务实现好友服务、公会服务。
    * 基于分布式消息队列服务实现聊天服务。
  * 设计UE和服务器共享的代码库的方案，跨平台、跨语言转表和读表解决方案。
  * 接入UE客户端的网络通信层、RPC层、配置管理（包含C++、Lua以及蓝图支持）。

### 《钢之炼金术师》 - 手游 - 服务端核心框架和系统研发/技术主程

* ***2019-2023年，海外已上线，国内未上线。参与从0到1的研发流程，2022年后去做新项目，此项目继续维护框架升级和公共组件。***
* **服务器框架和解决方案**（详见下方 **[主要成果](#主要成果)** 中的 **[高性能、全异步、跨平台、去中心化游戏服务器框架](#game-server-framework)**）
  * 包含整个服务器的协程RPC、协程任务、服务发现、策略路由、通信管理等。
  * 包含一些分布式系统的公共组件和服务，以降低业务开发时对状态管理的复杂度。（包含对象路由系统、基于WAL的一致性管理机制，订阅缓存服务、分布式事务等，详见下方 **[主要成果](#主要成果)** 中的 **[多种去中性化的分布式系统解决方案](#distributed-systems)**）
  * 部分运维流程和工具支持。
* 多个业务功能服务和流程（此项目在我转去做Pix项目后转交给其他人维护，后续持续提供框架层升级优化和技术指导）
  * 好友服务、公会服务的基础框架流程（使用分布式事务方案，但未实现为通用方案），后续业务内容指导并交给其他成员维护。
  * 多写单读异步任务系统和邮件系统的主体框架流程和部分业务功能接入。
  * 设计并实现基本的玩家数据管理、模块管理和道具流转管理规范，关卡管理、章节管理、卡牌和装备等。
  * 任务系统、商场系统、开放平台接入、支付系统接入、安全组件方案和接入等、排行榜组件接入（抽象统一对外API、可配置对应公司内多种排行榜系统）等等。
  * GM服务（对外提供Web API）和主体框架流程和部分业务功能接入
* 设计Unity和服务器共享的代码库的方案。
* 工程管理、CI、CD流程优化和部分工具支持。
  * 包含部分AI相关的工具：LLM API代理服务、和海外合作方的TAPD自动翻译等。

### 《疯狂动物城》 - 手游 - 三消+养成 - 服务端研发

* ***2017-2019年，已上线。项目早期加入。***
* 协程RPC、协程任务组件优化。一些杂项的老框架优化。
* 多个业务功能服务和流程
  * 好友服务、邮件系统、任务系统、商场系统、开放平台接入、支付系统接入、排行榜组件接入、安全组件方案和接入等等。
  * GM服务（对外提供Web API）和主体框架流程和部分业务功能接入。
  * 战斗验证服务（基于客户端和服务器共享代码库），包含在线验证和离线验证。
* 设计Unity和服务器共享的代码库的方案，包括初版战斗系统业务逻辑实现（后续交给其他人维护）。
* 工程管理、CI、CD流程优化和部分工具支持

## 2016年10月 — 2017年07月：上海格奕网络科技有限公司 - 服务端技术负责人

* 酋长万岁 - 手游 - MMORPG
  * 服务器框架维护和优化（包含负载均衡、故障转移等，主要是[atframework](https://github.com/atframework)）
  * 游戏服务器架构设计和开发，系统方案设计和部分实现
    * 跨平台转表工具及加载
      * 系统支持 linux、macOS、Windows、Android、iOS
      * 语言支持: c++、lua和c\#\(unity+mono,.net core, .net framework\)、javascript、python等
    * 自研协程系统和相应的调度器和RPC系统及协程栈池
    * 自研redis cluster高可用接入方案
    * 各项服务器系统接入的Unity 3D适配（atframework的网关层接入、断线重连、客户端加密和密钥交换和网络层优化，转表工具支持）
    * 服务器框架的跨语言支持（实现了纯C binding和C# binding）
  * 内部devops工具、发布工具的开发和维护（包含自研开发发布工具、jenkins等）
  * 客户端部分底层模块的适配和优化(主要是接入Protobuf v3的动态Message的非反射实现)
  * 客户端脚本化打包流程和持续集成
  * 服务器部分逻辑和性能分析及优化
  * 程序组项目团队管理和质量控制
  * 周边工具的开发与维护

## 2014年10月 — 2016年10月：上海莫游网络科技有限公司 - 技术合伙人

* 战将天下 - 手游 - 卡牌
  * 服务器框架维护和优化（包含负载均衡、故障转移等）
  * 游戏服务器架构设计和开发，系统方案设计和部分实现
    * 包含不停服更新、加密和反作弊、断线重连、（灰度）多平台更新策略等
    * 跨平台转表工具及加载
      * 系统支持: linux、macOS、Windows、Android和iOS
      * 语言支持: lua、c++、javascript、python等
    * 自研协程系统和响应的调度器和RPC系统
    * 自研redis cluster高可用接入方案
    * 实现不停服更新
  * 内部devops工具、发布工具和运维系统的开发和维护（包含自研开发发布工具、jenkins、仓库管理、运维系统等）
  * 客户端底层模块的设计、性能分析和优化（如：自适应LRU内存缓存系统、资源加密方案、基于bsdiff的差分更新等）
  * 服务器部分逻辑和性能分析及优化
  * 程序组项目进度管理，质量控制和团队管理
  * 产品方向性讨论、系统设计和功能设计
  * 程序组人才培养
  * 周边工具的开发与维护

## 2011年06月 — 2014年10月：腾讯科技（上海）有限公司 - 服务端研发

* Paradise Life项目后台开发 - Facebook - 页游 - SLG
* QQ天堂岛页面开发 - 页游 - SLG
* Lutos项目后台开发 - 页游 - RPG
* Milan项目后台开发 - 页游 - 养成类
* Pluto项目后台开发 - 页游 - RPG
* Polar项目后台开发 - 手游 - 休闲类
* Chuzzle项目后台开发 - 手游 - 休闲类
* 北极光Seed&手游项目组自动构建&发布平台开发维护
* 北极光Seed&手游项目组公共库开发及维护
* 北极光Seed&手游项目组后台自动化自测、压测工具开发及维护

## 2008年09月 — 2012年06月：华东理工大学 （本科）

* 集成GIS与OSG的虚拟应急救援系统关键技术研究和实现 - 国家级大学生创新项目，项目编号：101025126，项目组组长
* 基于WebService的高校教学科研管理平台设计与开发 - 校USRP项目，项目编号：20100732，项目组组长

# 主要成果

* Github-主页: <https://github.com/owent>
* Github-**【CNCF云原生计算基金会-可观测性领域-opentelemetry-cpp核心贡献者】**: <https://github.com/open-telemetry/opentelemetry-cpp>
  * C++/C++ Contrib 子板块 Approver 角色和主要贡献者之一。
* **AI 相关的探索和研发**
  * [AICodeReviewer - AI自动化Code Review](https://github.com/atframework/AICodeReviewer/), 文档 <https://aicr.atframe.work/>
    * **已经上线部署并帮前后端多个组件发现了 1000+ BUG。**
    * 内置Agent。包含任务规划、模型选路、ReAct流程、沙箱机制、自回归分析优化、知识库以及索引优化机制等。组件插件化设计。
    * 特色功能: 模型链、专项Agent、按任务复杂度路由、技能路由、多种知识库方案。知识库、技能路由、任务模型路由、专项Agent策略等的自回归评估方案。
    * 集成多个VCS工具(github,gitea,p4)和多种IM 工具(飞书、企业微信、slack、discord、telegram)
  * [LLMUsage - 统计本机的所有AI agent用量](https://github.com/owent/llm-usage/), 文档 <https://llm-usage.atframe.work/>
  * CoAgent（还在改进中，未全部完成，暂未开源）：适用于游戏工程的任务派发、跨Agent协作、自动协调和跨设备任务调度方案。类似Orca，但有更复杂的Worker管理、调度和Agent执行过程中的实时协调能力。
    * 分管理端（Workspace）、服务中继（Hub）、工作机端（Worker）、Agent集成MCP工具四个组件。允许管理端远程管理工作机。
    * 管理端和工作机都内置Agent，并可以通过ACP或A2A调用本机的外部Agent（Codex、zcode、pi、oh-my-pi、Antigravity等）。并配置模型链指向本机的不同Agent的不通模型+思考强度。
    * 管理端可根据任务内容分发到工作机上，并自动决策使用的任务模型链。也可以本地运行。
    * 管理端、工作机、外部Agent直接集成MCP时，执行任务会自动上报涉及的资源并互相发现冲突并协调工作。
* **UE DS性能优化分析和方案设计评估**
  * 网络同步、链路加速、种子进程等
* <strong id="game-server-framework">高性能、全异步、跨平台、去中心化游戏服务器框架</strong>（ [atframework](https://atframe.work/) ）:
  * 开源地址: <https://github.com/atframework>, 文档: <https://atframe.work/>
  * 现代化C++框架，支持覆盖C++14到C++26。跨编译器Clang、GCC、MSVC支持，跨平台Linux、macOS、Windows支持。
  * 深度集成可观测性，以及基于可观测性的HPA。可以和K8S HPAv2打通并提供 <strong id="stateful-hpa">通用且高度可定制化的有状态服务的HPA解决方案</strong> 。
    * 自动处理和管理可观测性生态的语义转换、性能优化。
    * 提供易于使用的接口以便业务层基于可观测性生态去实现一些业务策略。
  * 基于协程和模板引擎的RPC框架和，支持自定义接入层扩展。
    * 支持传统有栈协程和C++20无栈协程，设计并实现了 **一键切换底层协程模型** 的方案，业务层无感知。
    * 内置支持receiver和sender模式和易于使用的组件（类似于golang的 chan 、Rust的 std::sync::oneshot 、C++ 26 execution::sender/receiver）
    * 一定程度支持任务编排、DAG能力(类似于 C++26 execution中的部分任务关系管理)。
    * 模板引擎同时用于多个其他工具流，易于扩展各类代码生成流程。
  * 设计并实现提供 **基于WAL的分布式系统一致性管理算法库** 。自带订阅管理、快照压缩和增量同步。支持任意类型和按业务需求定制化。
  * 提供面向Client的网关服务(atgateway)和用于服务流量治理的atproxy服务。
    * 支持包含全球同服时的多级代理方案，利用便宜的公网链路降低成本的方案等。
    * 分别实现UE通过客户端链路和通过UE DS链路和服务器打通的方案。
    * (已支持后量子加密算法)
  * 设计并实现 <strong id="distributed-systems">多种去中性化的分布式系统解决方案</strong> ，包含:
    * **对象路由系统**（业务层关注对象和action，消息路由、重试、路由表刷新和生命周期交给框架层处理）
    * 用户对象的多写单读的异步执行队列
    * 通用的 <strong id="distributed-transactions">分布式事务解决方案</strong>
      * 抽象事物管理和底层机制，共享协调者服务， 设计定制化机制以适用于任意业务数据类型和支持业务层定制化。
      * 支持TCC和best-effort模型
      * 支持按业务特性配置性能和一致性取舍（默认Wound-wait，fallback wait-die冲突处理模型，支持Read Your Writes可见性等）
    * 支持海量通道的 <strong id="distributed-message-queue">分布式消息队列系统</strong>
      * 支持共享订阅，大量订阅者时自动削峰。
      * 支持乐观锁和私有数据区（类似于KV数据库），以支持某些业务 **托管有状态数据的管理并同时确保一致性能力** 。
    * **通用缓存服务**。支持主动推送数据的快缓存和仅通知失效的慢缓存。
    * 多种涉及社交关系的服务，包括 好友服务、工会服务、组队服务等等（依赖 **[通用的分布式事务解决方案](#distributed-transactions)** 或 **[分布式消息队列系统](#distributed-message-queue)** ）。
  * 提供一些常见服务的基础版本，比如合规服务、排行榜等。具体业务可以持续扩展。
  * 设计并实现 <strong id="p2p-market">P2P交易行系统</strong>
    * 去中心化，全区全服，支持特殊区域隔离。全服订单数据和搜索推荐达到秒级实时性。
    * 包含拍卖/一口价这种 **点对点交易行和同质化交易行（类似证券交易，在线撮合并根据全服市场交易情况动态调整基准价格）** 两种。
    * 基于可观测性的动态撮合策略、视图缓存策略和搜索缓存策略。
    * 支持任意的多标签组合（包含装备的随机词条、职业限定、套装等）的搜索和推荐，支持价格排序和推荐分排序。
    * 包含多种策略的个性化推荐（热销、近期热度高、帮玩家凑套装、帮玩家凑同品质全套装备等）。
    * 订单管理服务、搜索服务、商品索引服务、订单撮合服务、动态价格计算都有主从角色、聚合计算、自动容灾以及用于平行扩容的Sharding设计。
      * 搜索服务和商品索引服务包含只读副本以及相应的同步机制以降低写节点压力。（之前游戏中所有的掉落物都会查询交易行以获得市场化估值，产品查询非常高频）
      * 搜索服务包含首页缓存、分组预取（组内多主多从）等算法以提高缓存命中率和平衡扩容能力。
        * 订单搜索和推荐时含虚拟分组，低容量时全局聚合多分组。容量过高时自动降级为按虚拟分组子集。
        * 产品搜索和推荐时聚合分组，通过主从来降低缓存击穿回落流量到上游服务。
      * 商品索引服务使用按Slot的多分组机制，组内主从同步，多主多从，搜索时多分组聚合的方式来平衡实时性和Sharding能力。
    * 对每类服务定制化增量泄露检查和GC机制。
  * **维护管理团队共享的AI agent提示词工程（包含一些探索性实验性质优化）**
    * 包括基础Agent规则、skills优化。以及一些优化工具的集成（比如tgrep、codegraph这类通过搜索引擎技术或RAG技术减少token消耗的方案尝试）
  * 同款 <strong id="golang-framework">golang版本框架</strong> <https://github.com/atframework/atsf4g-go>
    * ***目前应用框架层能力未全部完成，可观测性和一些分布式系统的生态建设也落后于C++版本***
    * 通信层和C++打通，app管理配置结构和C++互通
    * 和C++层同款RPC框架和协程任务系统
      * 针对golang内置的线程池和协程机制，设计了一个 ActorExecutor 和抢令牌模型。允许多个 ActorExecutor 之间在多个线程上并发执行，对单个 ActorExecutor 而言保证同时只有一个线程在运行，且支持多任务并行（RPC的IO期间让出令牌给其他协程任务）。
    * 除构建系统外，业务开发工具链也是和C++同款，包括模板引擎、导表工具等等。

> * [C++ Utility库](https://github.com/atframework/atframe_utils)
> * [libatbus - 高性能进程间通信和管理(C++版本)](https://github.com/atframework/libatbus)
>   * 跨平台，高性能。支持Windows、macOS、Linux。
>   * 动态拓扑，适用于策略路由，动态拓扑和上云时动态切换代理节点。
>   * 支持 tcp、pipe、共享内存通道。
>   * 支持golang版本并且和C++版本互通。
>   * Linux 下无加密无压缩时单核CPU承载近400万QPS或50+Gbps吞吐，带加密时160万+QPS或接近30+Gbps吞吐。同时开加密和压缩时160万+QPS或10+Gbps吞吐。
>   * 详细压测报告 <https://github.com/owent/libatbus/blob/main/docs/Benchmark.md>
>   * (已支持后量子加密算法)
> * [libatbus-go - 高性能进程间通信和管理(golang版本)](https://github.com/atframework/libatbus-go)
>   * 跨平台，高性能。和C++版本互通。
>   * 支持C++版本共享内存/本地内存通道外的所有通道。
>   * Linux 下无加密无压缩时平均到单核（算上GC开销）CPU承载260万+QPS或40+Gbps吞吐，带加密时80万+QPS或接近20+Gbps吞吐。同时开加密和压缩时接近80万QPS或接近6Gbps(解压方)/3Gbps(压缩方)吞吐。
>   * 详细压测报告 <https://github.com/atframework/libatbus-go/blob/main/docs/Benchmark.md>
>   * (已支持后量子加密算法)
> * [libatapp - 服务器应用框架(C++版本)](https://github.com/atframework/libatapp)
>   * 跨平台，高性能。支持Windows、macOS、Linux。
>   * 支持打通业务逻辑服务和UE DS。
>   * 集成服务发现。支持多种连接层，支持自定义连接层扩展能力。（腾讯内部版本接入tbuspp作为其中一种扩展通信层，并且可以很容易升级或更换这类组件）
>     * 基于任意标签组合的策略路由和动态网络拓扑支持。
>     * 提供简单拓扑模式以避免UE DS频繁启停时引起服务发现和拓扑网格频繁变化。
>     * 支持UE DS种子进程fork创建子进程(提供部分调度暂停；重置各类随机数种子，UUID分配器；管理通信fd等)。
> * [libatapp-go - 服务器应用框架(golang版本)](https://github.com/atframework/libatapp-go)
> * [atsf4g-co - 完整游戏服务器解决方案(C++版本)](https://github.com/atframework/atsf4g-co)
> * [atsf4g-go - 完整游戏服务器解决方案(golang版本)](https://github.com/atframework/atsf4g-go)
> * [cmake-toolset - 跨平台构建系统](https://github.com/atframework/cmake-toolset)
>   * 也用于跨客户端（包括UE、Unity等）、服务器的依赖构建。用于管理客户端、服务器共享模块。
> * [AtgwInnerCli-CSharp - atgateway的C\#适配](https://github.com/atframework/AtgwInnerCli-CSharp)（纯C客户端API的包装，可用于Unity 3D）

* 高性能、跨平台C++协程框架: [libcopp][1] 。支持传统有栈协程和C++20无栈协程。提供同一设计模式抽象。
* Redis高可用解决方案:  [hiredis-happ](https://github.com/owent/hiredis-happ)（支持redis cluster集群，支持自动重试、断线重连、按需连接）
* Excel转表工具集（Excel -&gt; Protobuf、Lua、Msgpack、Json、Xml\Javascript、UnrealEngine DataTable）: <https://github.com/xresloader>
  * 腾讯内部跨多个BG，数十个项目组使用。
  * 文档: <https://xresloader.atframe.work>
  * 转表核心引擎: [xresloader](https://github.com/xresloader/xresloader)
  * 批量转表规范: [xresconv-conf](https://github.com/xresloader/xresconv-conf)
  * 跨平台批量转表CLI工具: [xresconv-cli](https://github.com/xresloader/xresconv-cli)
  * 跨平台批量转表GUI工具: [xresconv-gui](https://github.com/xresloader/xresconv-gui)
  * 读表代码生成器: [xres-code-generator](https://github.com/xresloader/xres-code-generator)
  * 二进制Dump工具: [xresloader-dump-bin](https://github.com/xresloader/xresloader-dump-bin)

* Github release集成工具: [Upload To Github Release][3] , 商店地址: <https://github.com/marketplace/actions/upload-to-github-release>
* DDNS工具(Rust lang): [ddns-cli](https://github.com/owent/ddns-cli)
* 企业微信机器人服务(Rust lang): [wxwork_robotd](https://github.com/owent/wxwork_robotd)
* coredns插件-返回记录过滤(golang): [coredns-filter](https://github.com/owent/coredns-filter)
* coredns插件-nftables集成(golang): [coredns-nftables](https://github.com/owent/coredns-nftables)
* Github-个人Utility工具集: <https://github.com/owent-utils>
* 编译器构建脚本(最新版本 [GCC](https://github.com/owent/bash-shell/tree/main/GCC%20Installer)和[Clang+LLVM+Libc++](https://github.com/owent/bash-shell/tree/main/LLVM%26Clang%20Installer))
* WordPress代码高亮插件: [WP-Code-Highlight.js](https://wordpress.org/plugins/wp-code-highlightjs/)
* 静态化博客系统主题 [hexo-theme-distinctionpp](https://github.com/owent/hexo-theme-distinctionpp)、[hugo-theme-distinctionpp](https://github.com/owent/hugo-theme-distinctionpp)

生命不息，折腾不止，平常写的小玩具和小工具就不列举了。

# 获奖&专利

1. 2009年12月 华东理工大学，国家励志奖学金
2. 2009年12月 “中国电机工程学会杯”全国大学生电工数学建模竞赛，三等奖
3. 2010年10月 ACM（Association for Computing Machinery,国际计算机协会） 第35届 ACM-ICPC 亚洲区预选赛-天津赛区，银奖
4. 2012年09月 华东理工大学，校一等奖学金
5. 专利：ZL 2021 1 0187616.4 :《一种远程过程调用RPC服务调用方法和相关装置》
6. 专利：ZL 2019 1 0193906.2 :《应用复盘校验处理方法及系统》

[1]: https://github.com/owent/libcopp
[2]: https://xresloader.atframe.work/
[3]: https://github.com/xresloader/upload-to-github-release
