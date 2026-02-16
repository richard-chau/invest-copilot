# invest-copilot 可行性与竞品分析（2026-02-14）

## TL;DR（先给结论）
- 可行，但**不要从零做交易底座**。行情、下单、账户、风控指令都应先接现成 API。
- 竞品很多，尤其在“自动化执行”层；你应做的是**策略工程化 + 可观测性 + 交易SRE**，而不是重复造 broker / 回测内核。
- 第一阶段建议做到：`单券商 + 纸交易 + 单腿/Bracket/OCO + 告警 + 回测复盘`。

## 1) 竞品地图（避免 reinvent wheel）

### A. 底层交易基础设施（应复用）
1. Alpaca
- 有股票/期权交易 API、Bracket/OCO 等高级订单能力。
- 适合作为首个集成对象（开发者生态成熟，纸交易路径清晰）。

2. Tradier
- API 覆盖 options/multileg/OCO/OTO/OTOCO，对期权自动化友好。
- 如果你重点做期权策略执行，可作为第二优先。

3. Public API
- 提供股票/ETF/期权（含多腿）读写能力。
- 明确有个人 API 使用边界（个人非商用），如果未来做 B2B/B2C 平台要谨慎。

4. moomoo OpenAPI
- 有跨市场和交易接口、支持仿真和实盘。
- 作为特定市场补充可行，但工程门槛/运维模型与上述美股主流 API 不同。

5. IBKR API
- API 成熟、订单类型丰富、支持复杂订单（如 bracket 思路）。
- 适合后续专业用户阶段，不建议作为 v1 首发（接入复杂度高）。

### B. 上层产品竞品（你会直接撞上的）
1. Option Alpha
- 无代码自动化 + 多券商集成（含 Schwab/Tradier/tastytrade 等）。
- 说明“自动化期权”赛道已经成熟，通用功能同质化明显。

2. Composer
- 强在“组合自动化执行 + 策略模板市场”。
- 用户心智是“把策略托管给系统执行”。

3. Capitalise.ai
- 强在自然语言自动化和易用性。
- 但其公开帮助文档显示传统期货/期权支持仍有限，给你留了“专业期权执行”空间。

4. Autopilot
- 偏“跟随组合/信号自动执行”，验证了“忙碌用户愿意自动化委托”这件事。

5. QuantConnect LEAN / Backtrader / vectorbt
- 回测与研究层已有成熟方案，应复用，不应自造回测引擎。

## 2) 可行性判断（技术 + 产品）

### 技术可行性：高
- 你的需求 70% 属于“集成工程”而非“底层科研”。
- 核心难点不在下单 API，而在：
  1. 订单状态机一致性（部分成交、撤单、重试、幂等）。
  2. 实时监控与告警（掉线、拒单、延迟飙升）。
  3. 期权策略风控（0DTE 极端波动、流动性、滑点）。

### 商业可行性：中高（取决于差异化）
- 通用“自动交易”已红海。
- 你有机会的切口是：
  1. 面向软件架构师的“交易系统化工作流”（像管理生产系统一样管理仓位）。
  2. 交易 SRE 能力（运行手册、告警分级、事后复盘）。
  3. 0DTE 的“退出纪律自动化”（止盈/止损/减仓/时间止损）。

## 3) 建议做到什么程度（分阶段）

### Phase 0（1-2周）: 不下真钱
- 接 1 家券商（建议 Alpaca）。
- 接现成回测（vectorbt 或 LEAN 其一）。
- 统一领域模型：`Signal -> Intent -> Order -> Fill -> Position -> RiskEvent`。
- 输出：可回放、可观测、可告警的纸交易闭环。

### Phase 1（2-4周）: 可用 MVP
- 仅支持 2-3 种订单：单腿、Bracket、OCO。
- 仅支持 1-2 个策略模板：趋势跟随 + 波动率/ATR 噪声过滤。
- 加入“硬风控闸门”：
  - 单日最大亏损
  - 单策略最大并发仓位
  - 开仓时间窗与强制平仓时间
- 输出：忙碌用户可“托管执行 + 关键告警”。

### Phase 2（4-8周）: 差异化能力
- 增加策略插件体系（筛选、入场、出场解耦）。
- 增加交易事故体系：拒单、滑点超阈值、延迟异常自动降级。
- 增加复盘报告：策略版本、参数、市场环境、执行偏差。
- 输出：从“自动下单工具”升级为“交易运维系统”。

## 4) 明确不做（先不做）
- 不自建行情采集基础设施（先用券商/数据商）。
- 不自建回测内核（先用 LEAN/vectorbt/backtrader）。
- 不做多券商并发首发（先单券商做稳定性）。
- 不做“全自动 0DTE 全策略覆盖”（先聚焦 1-2 个受控模板）。

## 5) 首选技术栈建议（最小可行）
- 执行层：Alpaca 或 Tradier（二选一先落地）
- 回测层：vectorbt（快）或 LEAN（更完整）
- 编排层：Python + FastAPI + Redis + Postgres
- 实时事件：WebSocket + 任务队列（RQ/Celery 任一）
- 告警：Slack/Telegram + 邮件双通道
- 可观测：OpenTelemetry + Prometheus + Grafana

## 6) 关键风险
- 合规与账号权限：不同券商对自动化和期权等级限制不同。
- API 条款边界：如 Public 的个人 API 非商用限制。
- 0DTE 风险：极端行情下挂单失真、滑点、流动性骤降。
- 运营风险：网络抖动/回调丢失导致状态不一致。

## 7) 数据源深化（美股 + 美股期权，含 L2）

### 7.1 先澄清：OpenBB 是什么
- OpenBB 更像“数据接入与分析工作台/框架”，不是单一交易所级原始数据源。
- 它的价值在于：统一 provider 接口、可插拔扩展、降低供应商切换成本。
- 结论：可把 OpenBB 作为“上层整合层”，但底层 L1/L2/L3 仍要选具体数据商/交易所 feed。

### 7.2 数据源分层（不要混着选）
1. 交易执行型券商数据（顺手、易落地）
- 代表：Alpaca、Tradier、IBKR。
- 优点：接入简单、可直接下单、成本对个人友好。
- 缺点：在 L2 深度、低延迟一致性、历史深度方面通常不如专业数据商。

2. 聚合型数据 API（研发快、覆盖广）
- 代表：Polygon、Databento、Theta Data（期权侧）。
- 优点：开发体验好，历史 + 实时通常更统一。
- 缺点：越接近全量/低延迟，费用越高；部分高级场景需单独 license。

3. 交易所/直连级数据（最强但最重）
- 代表：Nasdaq TotalView、Cboe 深度类 feed、OPRA 深度链路（经授权分发）。
- 优点：深度和时效最好，可做更细粒度微结构策略。
- 缺点：接入与合规复杂、费用结构重（尤其 non-display / redistribution）。

### 7.3 针对你（美国股票 + 美国期权）的建议顺序
1. 自用 MVP（最快落地）
- 执行：Alpaca 或 Tradier（二选一）
- 数据：先 L1 + 期权实时（OPRA 或券商实时）+ 基础 Greeks/IV
- 目标：先把“策略插件 + 风控 + 自动退出 + 告警”跑稳

2. 进阶（需要更深度）
- 股票 L2：优先评估 Databento / IEX 深度能力，或 Nasdaq/Cboe 深度数据经分发商接入
- 期权高频细粒度：评估 Theta Data 与 Databento（看你对历史深度、流式并发、预算的平衡）

3. 如果以后开源给他人
- 采用 provider adapter：`market_data_provider` 与 `execution_provider` 双接口
- 核心仓库仅保留抽象层 + 默认开源适配器；商业/付费数据做可选插件

### 7.4 免费/低成本起步选项（先省钱验证）
- Alpaca Basic：股票 IEX、期权 indicative；付费层可上完整 SIP/OPRA。
- Tradier：对 brokerage account holder 提供实时股票/期权数据（API 文档说明）。
- Polygon：有免费与个人档，实时/历史能力按档位升级。
- Databento：有免费 credits，历史按量付费；实时和 license 需按数据集评估。
- Theta Data：有明确零售订阅档位，适合期权研究与中等实时需求。

> 说明：市场数据价格经常变化，且受“是否专业用户（pro/non-pro）”“是否展示/非展示用途”影响，最终要以下单前当日官网条款为准。

## 8) 毫秒级 vs 微秒级：到底做到什么程度

### 8.1 毫秒级（可实现，适合你当前阶段）
- 可达成场景：
  - 事件驱动（WebSocket）而非轮询
  - 风控与信号决策在本地内存完成
  - 下单链路幂等、异步化，避免阻塞
- 现实预期：
  - 端到端“信号到下单”在几十毫秒到数百毫秒区间更现实（互联网 + 券商 API）。

### 8.2 微秒级（不建议现在追）
- 需要条件（缺一不可）：
  - 交易所附近机房共址（colo）
  - 交易所直连/专线，不走公共互联网
  - C/C++/FPGA 等极致低延迟栈
  - 严格时钟同步、内核旁路、网络栈调优
- 对当前目标（个人先用 + 模块化开源）性价比极低。
- 结论：现在追“稳定的毫秒级 + 可观测性 + 纪律化退出”收益更大。

## 9) 你问的核心问题：既然有竞品，为什么还自己做？

### 9.1 直接用现成产品的适用条件
- 你只要“稳定自动执行 + 少量参数可配”
- 不需要策略代码主导权
- 不需要自定义风控/告警/复盘协议

### 9.2 自己做（或开源核心）的适用条件
- 你要“策略与风控可编程、可插拔、可审计”
- 你要把交易当工程系统维护（版本、变更、告警、事故复盘）
- 你未来想扩展到多数据源/多券商，避免平台锁定

### 9.3 折中路线（建议）
1. 先接现成执行与数据，不造轮子。
2. 自己只做“控制平面”：策略插件、风控闸门、可观测、复盘。
3. 若 4-8 周后使用频率和收益不成立，立即停，不继续投入。

## 10) 结合你偏好的监控告警栈
- 可观测：Datadog（你已有会员）
- 告警通道优先级：
  1. Bark（iPhone push，低延迟）
  2. Telegram（冗余）
  3. Email（审计与留痕）
- 建议告警等级：
  - P0：拒单/风控熔断/仓位超限（立刻 Bark + Telegram）
  - P1：滑点异常/延迟飙升（Bark）
  - P2：常规状态与日终总结（Email）

## 11) 下一步需要你提供的信息（以便落地）
1. 券商优先级（Alpaca / Tradier / IBKR 三选一先做）
2. 月度数据预算区间（例如：<$100、$100-300、$300+）
3. 你最先要自动化的 1 个策略（清晰到入场/出场/仓位规则）
4. 可接受最大回撤与单日亏损阈值
5. 是否只做美股时段，还是含盘前/盘后

## 参考来源（官方为主）
- Alpaca options/trading docs: https://docs.alpaca.markets/docs/options-trading
- Alpaca orders (Bracket/OCO): https://docs.alpaca.markets/docs/trading/orders/
- Tradier API Hub: https://docs.tradier.com/
- Tradier OCO/OTO/OTOCO: https://docs.tradier.com/reference/brokerage-api-trading-place-oco-order
- Tradier multileg: https://docs.tradier.com/reference/brokerage-api-trading-place-multileg-order
- Public API: https://public.com/api
- Public API disclosure (individual/non-commercial): https://public.com/disclosures/individual-API-program
- moomoo OpenAPI: https://openapi.moomoo.com/moomoo-api-doc/en/
- IBKR API (TWS/API docs): https://ibkrcampus.com/campus/ibkr-api-page/twsapi-doc/
- IBKR bracket concept: https://interactivebrokers.github.io/tws-api/bracket_order.html
- Option Alpha integrations: https://optionalpha.com/integrations
- Option Alpha live trading docs: https://docs.optionalpha.com/platform/settings/live-trading
- Composer: https://www.composer.trade/
- Capitalise.ai: https://capitalise.ai/
- Capitalise.ai（futures/options 支持说明）: https://support.capitalise.ai/en/articles/11378656-does-capitalise-ai-support-futures-and-options-trading
- Autopilot: https://www.joinautopilot.com/how-autopilot-works
- QuantConnect LEAN: https://www.lean.io/
- vectorbt docs: https://vectorbt.dev/documentation/
- Backtrader: https://www.backtrader.com/
- OpenBB provider extension docs: https://docs.openbb.co/platform/developer_guide/data_provider
- OpenBB providers docs: https://docs.openbb.co/odp/python/extensions/providers
- OpenBB data extensions list: https://docs.openbb.co/platform/usage/extensions/data_extensions
- Alpaca market data plans: https://docs.alpaca.markets/docs/about-market-data-api
- Alpaca real-time options feed: https://docs.alpaca.markets/docs/real-time-option-data
- Tradier market data: https://docs.tradier.com/docs/market-data
- Tradier options chains (Greeks/IV note): https://docs.tradier.com/reference/brokerage-api-markets-get-options-chains
- Polygon stocks pricing: https://polygon.io/stocks/
- Polygon options pricing: https://polygon.io/options/
- Databento pricing: https://databento.com/pricing
- Databento equities: https://databento.com/equities
- Databento options: https://databento.com/options
- Theta Data pricing: https://www.thetadata.net/subscribe
- Nasdaq BookViewer / TotalView overview: https://www.nasdaq.com/solutions/data/equities/nasdaq-bookviewer
- Nasdaq US Equities Price List 2025 (PDF): https://www.nasdaqtrader.com/content/ProductsServices/PriceList/Nasdaq_US_Equities_Price_List_2025.pdf
- Cboe One Options Feed: https://ww2.cboe.com/market_data_services/us/options/cboe_one/
- IBKR market data pricing: https://www.interactivebrokers.com/en/pricing/market-data-pricing.php
- Polygon L2 FAQ (stocks): https://polygon.io/knowledge-base/article/does-polygon-offer-level-2-data
- Databento market data schemas (MBP/MBO): https://databento.com/docs/knowledge-base/new-users/market-data-schemas
- IEX market data connectivity (TOPS/DEEP/DEEP+): https://www.iexexchange.io/products/market-data-connectivity
- Datadog monitor notifications: https://docs.datadoghq.com/monitors/notify/
- Bark (open-source iOS push): https://github.com/Finb/Bark
