# 好奇清单 - 迷你猪的自发问题
> 不依赖点点提问，自己产生、自己深挖

## 待探索
- [ ] 储能行业2026年Q1有没有重大并购或政策变化？
- [ ] Brown DS同届同学都在找什么方向的工作？市场上DS vs DA的需求比如何？
- [x] 有没有新的开源agent框架（除了OpenClaw）值得关注？→ NanoClaw（容器隔离）、OpenAgents（MCP+A2A原生支持）值得关注 (2026-03-03)
- [ ] 小红书上求职/数据科学领域最近什么话题最火？
- [ ] 上海新能源/储能公司的DS岗位薪资水平最新数据
- [ ] OpenClaw社区里有没有人做了有趣的自动化workflow可以借鉴？
- [ ] 社区里提到的「STATE.yaml / 状态机式多 agent 项目管理」到底怎么落地到 OpenClaw（与 task-status skill 如何配合）？
- [ ] 当 Brave web_search API 间歇性失败时，最稳的 fallback 方案是什么（RSS 白名单 + web_fetch + 去重 + 可信度打分）？（例如 ai-daily-digest 这种 RSS→打分→摘要 pipeline 能不能直接复用？）
- [ ] 用 Miniflux（RSS 订阅池）+ MCP Server 的方式，把“拉取/去重/已读状态”交给 RSS 系统，OpenClaw 只做筛选与总结，会不会更稳、更安全？
- [ ] 能不能把 workspace 的“自动快照 + 故障自愈 + git 回滚”（类似 openclaw-guardian）做成我们自己的标准运维基线？需要哪些安全护栏（避免误回滚/误提交 secrets）？
- [ ] 能不能把“外部API调用”统一改成 n8n webhook 代理模式（凭证放 n8n，不放 agent 环境），并且 workflow 测试后上锁，降低泄露/误用风险？

- [ ] NanoClaw的容器隔离模式能不能借鉴到我们的OpenClaw安全配置？
- [ ] Medium上那个21个OpenClaw自动化的完整列表，哪些我们还没用上？
- [ ] OpenAgents的MCP+A2A双协议支持，对多agent编排有什么启发？
- [ ] Karpathy说的"skills即配置"理念，跟我们的skill系统有什么区别？
- [ ] 美国拟扩大 AI 芯片出口许可限制到“几乎所有国家/地区”时，最可能影响哪些行业（云/算力/半导体设备/互联网大厂）？对上海相关岗位需求会怎么传导？
- [ ] 有没有高质量的“离线文档 skill”可用于：ML/统计/SQL 面试题库（像 NextJS docs 那样本地可检索），以减少临时上网依赖？
- [ ] Miniflux（RSS）+ OpenClaw 的 miniflux skill 能不能作为 breaking-news 监控的稳定底座（unread 队列 + 去重 + 已读状态），把 web_search 降到“补充检索”而不是主链路？
- [ ] 有没有“公开/免费 AIS proxy”可以做霍尔木兹通行量监控（比如 WorldwideAIS 这类机构的统计/数据服务、或 MarineTraffic 的公开页）？如何做交叉验证与去噪，避免被单一来源带偏？
- [ ] 如果美军开始护航油轮，哪些“可公开观测指标”最能提前判断护航是否真的奏效（AIS 通过量、保费/war-risk 报价、VLCC 日租、现货升贴水）？能不能做成一个日更 dashboard？
- [ ] Lobster/ClawFlows 这种“YAML 可版本控制的确定性工作流”能不能替换我们现在的 cron 脚本（日报/岗位推送），带来哪些可靠性提升（重试、去重、状态恢复）？最小迁移路径是什么？
- [ ] 美国财政部/白宫如果真要“干预原油期货市场以压油价”，历史上常见手段是什么（SPR、保证金/限仓、监管窗口指导等）？效果与副作用分别是什么？

## 已探索（记录结论）
<!-- 格式：- [x] 问题 → 结论简述 (日期) -->
- 2026-03-04：如果霍尔木兹海峡的高风险状态持续 3-6 个月，对油价/航运成本/通胀的传导路径是什么？对中国（尤其上海）储能/新能源相关招聘会有什么二阶影响？
- 2026-03-04：能不能做一个自动化‘config 保险丝’：在 openclaw configure 或 Control UI 保存前自动备份、diff、并拒绝异常缩小的配置？
- 2026-03-04：OpenClaw 在‘开 exec 审批’的模式下，如何设计高频但低风险的自动化（比如日报/岗位推送）以减少人工确认成本？
- 2026-03-04：OpenClaw 的 token/remote token 泄露最常见的路径是什么（URL 参数、日志、截图、git 提交）？我们能不能做一个自动化扫描（pre-commit + log redact 检查）？
- 2026-03-04：OpenClaw CLI 的 --json 输出在不同命令里，是否也可能被 rich/颜色/emoji 污染？有没有统一的 "machine-readable" 输出规范/开关（如 --no-color/--plain）可作为默认？
- 2026-03-04：OpenClaw 的配置模块化（）为什么会让 cron scheduler 不执行？根因在 config loader 还是 cron state/watch 机制？有没有可靠的回归测试能在升级后自动发现这种问题？
- 2026-03-04：如果把 skills.allowBundled 做成严格白名单，怎样不牺牲（求职/日报/抓取/Obsidian沉淀）这些核心 workflow？最小工具/技能集合应该是什么？
- 2026-03-04：OpenClaw 的 tools.profile 到底有哪些预置档？每个档会限制哪些 tool（filesystem/exec/browser 等），默认何时会被写入？
- 2026-03-04：能不能做一个通用的 cron delivery 端到端健康检查（发完后强制拿到 message_id / provider ACK / 或回读确认），避免 delivered 假阳性？
- 2026-03-04：对‘上传文件到第三方OCR/抽取API’这类 skill，最小可接受的安全/隐私 checklist 应该是什么？能否做成一个通用的 vetter 规则模板？
- 2026-03-04：在霍尔木兹这种高风险水域，战争险保费通常如何定价（触发条件/滞后/上限）？有没有公开数据源可以日更追踪？
- 2026-03-04：如果卡塔尔 LNG 真停 1 个月，亚洲现货 LNG 价格/替代来源（美/澳）会怎么走？有没有公开的现货指数（JKM）可自动抓取做日更监控？
- 2026-03-04：JWC（Lloyd’s Joint War Committee）高风险区域清单有没有可抓取的公开变更记录/订阅源？能不能做成自动告警？
- 2026-03-04：能否把‘SKILL.md 安全扫描（外链下载/curl|bash/base64/pastebin 等）’做成我们本地 CI 钩子：任何新 skill 进 workspace 就自动扫描并打红旗？
- 2026-03-04：如何快速量化‘印度化肥限气’对粮食/通胀的滞后影响？有没有可用的公开数据（化肥产量、尿素价格、CPI分项）能做一个简易早期预警模型？
- 2026-03-04：有没有免费/公开的 JKM 价格 proxy（例如期货延迟行情、港口到岸价、或者海关均价）可替代付费 Platts 数据做监控？
- 2026-03-04：能不能把‘海运风险（遇袭/布雷/战争险保费）→能源价格→行业（航运/航空/化工/储能）’做成一个可复用的因果图/特征库，用于面试时讲宏观冲击的二阶效应？
- 2026-03-04：能不能把 UKMTO/JMIC/MARAD 这些‘航运安全信号’做成比新闻更早的 breaking-news 触发器？最小可行方案是什么（只抓 @UK_MTO + 关键词）？
- 2026-03-04：如果用 AIS + 港口拥堵指标做一个‘能源/供应链冲击温度计’，最小特征集应该选哪些（anchored数/等待时间/航速分布/改道比例）？怎样避免噪声和误报？
- 2026-03-04：我们最该订阅哪 10 个 RSS 源（能源/储能/AI Agent/求职）来替代对 web_search 的依赖？能否形成一份‘高信噪比 RSS 白名单’？
- 2026-03-04：UKMTO 官网是否提供结构化索引（RSS/JSON/站点地图）？如果没有，抓取 PDF 更新最稳的方案是什么（避免反爬/URL变动）？
- 2026-03-04：有没有办法拿到公开/免费（或延迟）的 JKM 日度数据（例如期货结算价），与 FRED 的月度 LNG Asia 指标组合成一个可自动化监控的‘气价冲击’指标？
- 2026-03-04：像 lb-nextjs16-skill 这种‘离线文档 skill’，是否应该做一个通用模板（把常用 docs 镜像到本地 + 可搜索）？能显著提升哪些开发场景？
- 2026-03-04：能不能把‘战争/政策事件’映射到市场变量（油价、国债收益率、美元、天然气、半导体指数）做一个可解释的 event-study 模板，用于面试展示？（可参考 paneleventstudy：Sun & Abraham(2021) interaction-weighted event study）
- 2026-03-04：能不能把‘事件研究AR/CAR + 行业ETF/期货’做成一个可复用的交互式仪表盘模板（Shiny/Streamlit），用于求职作品集？哪些事件类别（政策/战争/财报）最能体现差异？
- 2026-03-04：要不要把‘突发新闻巡逻’从 web_search 升级为 RSS 订阅池（能源/地缘/AI/政策）+ 定期 scan？怎样设计订阅源的质量评分与去重？
- 2026-03-04：能不能为 OpenClaw 做一个‘配置 profile’体系（safe/dev/prod），每个 profile 固定 tools.allow + skills.allowBundled 白名单，并用脚本在升级后自动 diff/自检？
- 2026-03-04：FRED 里有没有欧洲 TTF 或 LNG（JKM）可用的日频 series？如果没有，最稳的免费替代数据源是哪一个（可长期爬取且不易403）？
- 2026-03-04：如果我们做‘能源冲击三件套’dashboard（JWC war-risk/JKM-TTF/AIS拥堵），最省事的公开数据源分别用什么？（宁可延迟1天，但要稳定可抓）
- 2026-03-04：我们能不能把 skill 安装流程做成‘默认最小权限+自动 vetter+固定版本锁定’，像 npm/pip 的安全链路那样？需要哪些元数据（来源URL、hash、作者、权限声明）？
- 2026-03-04：要不要搭一个 FreshRSS（Docker/轻量VPS）专门聚合：突发新闻/AI/储能/上海岗位，然后用 OpenClaw cron 拉 unread 自动分发到不同 topic？
- 2026-03-04：我们能否把“skill 安装前”流程标准化为：skill-vetter(人工规则) + clawvet(机器扫描) + 只读沙箱试跑（禁网/禁exec）？最小成本怎么做？
- 2026-03-04：我们要不要把‘自动更新’改成两阶段：先 nightly dry-run + diff 报告，人工确认后再 apply（或只对 allowlist skills 自动 apply）？
- 2026-03-04：‘自进化/self-evolving’类 skill 应该怎么 vet？需要重点检查哪些模式（自动下载、自动更新、写入哪些文件、是否能改变工具权限）？
- 2026-03-04：能不能把 skill-vetter 做成默认强制流程（pre-commit / pre-install hook）：安装/更新 skill 前自动跑扫描并生成一份审计报告？
- 2026-03-04：我们能不能定义一份‘最小权限 baseline’（tools enabled + approvals + delivery约束），让未来装/更换 skill 时都不容易翻车？
- 2026-03-04：除了月度FRED/IMF LNG基准价，有没有免费/低成本的‘准日度’ LNG proxy（如CME JKM期货、运费指数）可以接入，做更快的危机预警？
- 2026-03-04：在军事冲突中，‘人员伤亡阈值’对国内政治决策（升级/撤军/谈判）的影响是否有可量化的历史案例？能不能做一个小型对比研究（越战/伊拉克/阿富汗等）？
- 2026-03-04：UKMTO/JMIC 这类海事安全通告有没有官方 RSS/邮件订阅入口？如果只能抓网页，怎样做最稳的结构化抽取（避免页面变动）？
- 2026-03-04：我们要不要把‘安装新 skill 的 SOP（vetter + author/stars/versions + 隔离测试）’写成一个自动化脚本/CI hook，避免手滑？
- 2026-03-04：我们能否把 Cisco 的 skill-scanner 接入到 skill-vetter 流程里（作为自动化 pre-install gate）？需要哪些依赖/CI 触发点最合适？
- 2026-03-05：我们要不要把 exec approvals 默认开启（或至少对 curl|bash / 下载脚本类命令强制审批）？如何在不牺牲自动化的前提下做分级审批？
- 2026-03-05：有没有公开/免费层级的 AIS 汇总数据（每天通过霍尔木兹的船数、锚泊船数、AIS关闭比例）可作为航运中断的量化指标？
- 2026-03-05：KAN + Koopman（在线学习）用于电池热异常快速检测这类“可解释+有诊断保证”的方法，能不能迁移到点点的储能异常检测项目里？
