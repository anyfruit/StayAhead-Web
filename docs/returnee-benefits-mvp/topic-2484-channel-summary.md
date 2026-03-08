# 留学生回国补贴信息汇总（topic 2484）— returnee-benefits-mvp 讨论汇总

> 更新：2026-03-06（America/New_York）
> 来源：本次对话中出现/被引用的内容 + 我在本机 terminal 对项目的实测结果。

## 0. 项目定位（一句话）
**returnee-benefits-mvp**：用“画像 → 匹配城市/区政策 → 生成可执行报告 + 待办清单/提醒”的方式，做结构化的海归回国福利/补贴政策库（“政策天眼查”）。

## 1. 已明确的产品/工程决策（从聊天中抽取）
1) **全站统一的“万事俱备结构”组件化**
- 抽统一组件 `DeepDiveSections`，用于 /result 政策卡、首页政策库等。
- 统一字段结构：流程/材料/规则/时限/坑/案例/入口/核验（以及可选：官方摘录）。
- 目的：即使信息不够深，也保持可行动的结构呈现（覆盖面优先）。

2) **策略：全面优先（覆盖面优先）**
- “条目不够深也要展示，但结构齐全、能行动”。
- 后续逐条从占位/粗版升级成可执行版。

3) **“官方原文摘录”不再强制**
- 组件逻辑为：`official_excerpt` 为空则不显示（不会用黄条强制提示）。
- 代码位置：`src/components/DeepDiveSections.tsx`。

4) **方向确认：走“政策天眼查”**
- 结构化政策数据库（可检索/可追溯/可更新）+ 与画像判定/待办联动。
- UI 美化放后（Phase 4）。

5) **数据互通/不串号：登录态画像与待办用服务端保存**
- /result 里：登录态优先从 `/api/profile` 读取画像与 todo 状态；未登录用 localStorage。
- 并将画像作为单一事实来源（例如：cscseStatus= DONE 会派生 todo 勾选状态，避免错位）。
- 代码位置：`src/app/result/page.tsx`，API：`src/app/api/profile/route.ts`。

## 2. 功能验收清单（聊天中给出的“明早验收”）
### A) /onboarding
- 城市列表出现：北京/广州/武汉/成都/大连/沈阳/哈尔滨/福州（以及上/深/杭）。
- 选中城市后，能看到该城市的 8 个核心区可勾选。

### B) 首页政策库（/）
- 城市筛选下拉包含上述城市。
- 选某城市后能看到该城市条目（城市级路径 + 区级住房支持占位/粗版）。

### C) /result
- 不串城：只显示用户选择的城市/区 + 全国通用。
- 政策展开结构统一（万事俱备结构）。

### D) “互通不崩”
- 勾选待办（尤其 cscse）不出现“建档未完成但清单已勾选”的错位。
- 登录态画像/待办不串账号。

## 3. 我在本机 terminal 的实际验证结果（2026-03-06）
### 3.1 本机 dev server 状态
- 发现本机已有 `next dev` 占用 3000，但出现“能连上 TCP 但 HTTP 不响应”的卡死症状。
- 已停掉该实例，改在 **3005** 重新启动：`npm run dev -- -p 3005`。

### 3.2 /onboarding 页面（curl 实测）
- `curl http://127.0.0.1:3005/onboarding` 的 HTML 中包含：
  上海/深圳/杭州/北京/广州/武汉/成都/大连/沈阳/哈尔滨/福州。

### 3.3 Onboarding 的“8 个核心区/城”来自代码（静态确认）
- `src/app/onboarding/page.tsx` 中 `DISTRICTS` 为每个城市配置了 **8 个区**（北京/广州/成都/武汉/大连/沈阳/哈尔滨/福州/上海/深圳/杭州）。

### 3.4 政策库数据覆盖（/api/policies）
- `GET http://127.0.0.1:3005/api/policies` 返回 policy 数：**91**。
- 覆盖城市：`all + beijing/chengdu/dalian/fuzhou/guangzhou/hangzhou/harbin/shanghai/shenyang/shenzhen/wuhan`。
- 观察到：
  - 北京/广州/武汉/成都/大连/沈阳/哈尔滨/福州/杭州：每城都有 **1 条 city=all + 8 条区级**（共 9 种 district，包括 all）。
  - **上海**目前只有 3 个区级（浦东/闵行/杨浦）+ 上海 city=all。
  - **深圳**目前只有 3 个区级（南山/福田/龙岗），暂未看到深圳 city=all 那条。

> 结论：新增城市的“8 区占位”是齐的；上海/深圳是否需要也铺满 8 区，需要进一步产品确认。

## 4. 待确认 / TODO
1) **上海/深圳是否也必须补齐到 8 个核心区各 1 条占位政策？**
- 若必须：补齐缺失区的“住房/租房支持（待补齐）”模板条目 +（深圳）补城市级路径条。

2) **修复/避免 next dev 卡死在 3000 的问题**
- 现象：TCP 可连、HTTP 不回包。
- 临时规避：统一用 3005；或加入 dev 启动脚本检测并清理僵尸进程。

## 5. 快速验收命令（terminal）
```bash
# 启动（建议 3005）
cd /Users/fruit/.openclaw/workspace/returnee-benefits-mvp
npm run dev -- -p 3005

# 基本可用性
curl -I http://127.0.0.1:3005/

# onboarding 城市是否出现
curl -s http://127.0.0.1:3005/onboarding | grep -E "北京|广州|武汉|成都|大连|沈阳|哈尔滨|福州"

# 政策城市覆盖
curl -s http://127.0.0.1:3005/api/policies | python3 -c 'import sys,json;d=json.load(sys.stdin);print(sorted({p["region"]["city"] for p in d["policies"]}))'
```

## 6. 追加记录（按时间顺序）

### 2026-03-06 — 展示规范：所有清单条目必须带“可一键直达”的官方链接
- 需求：政策汇总/可能清单/待办清单中，**每条**都要有“去官网查看”的关联链接（不是随便官网首页）。
- 落地：
  - API 层强制：仅返回 `status=verified` 且 `source.official_links.length>0` 的政策（否则不展示）。
  - UI 层恢复显示：政策详情展开区展示「去官网查看 ↗」按钮（最多3个链接）。
  - Todo/NextSteps 层补齐：为所有待办与步骤补了官方入口链接（12333/自然人电子税务局/政务服务平台/中留服/公积金小程序等）。
  - Todo 扩展：新增“出入境记录/医保服务平台/交管12123/人事档案”等高频必办事项，并为每条新增事项补齐官方链接。
  - 清单分级：在 /result 的“可领清单”中按优先级拆成两个列表：主线/高优先级 vs 小众/低优先级（如公积金异地转移）。

### 2026-03-06 — 扩容：上海/深圳补齐 8 个核心区；每区至少 5 条政策骨架
- 需求：
  - 上海/深圳：补齐到 onboarding 定义的 8 个核心区。
  - 已有城市：原每区 1 条占位 → 扩到每区至少 5 条（骨架覆盖，后续再逐条“可执行化”）。
- 实施：
  - 通过脚本 `scripts/expand_policies.py` 自动扩写以下 JSON：
    - `src/data/policies/{shanghai,shenzhen,hangzhou,beijing,guangzhou,chengdu,wuhan,dalian,shenyang,harbin,fuzhou}.sample.json`
  - 新增模板类目（每区凑满 5 条）：
    - 住房/租房支持（rent_subsidy）
    - 生活补贴/安家补贴（living_allowance）
    - 就业/见习/人才补贴（employment_support）
    - 创业补贴/场地支持（startup_support）
    - 个税/税费优惠（tax_benefit）
  - 深圳新增 city-level 路径条目：`shenzhen-hukou-path-sample`（region: shenzhen/all）。
- 证据（terminal）：
  - `GET /api/policies` 返回总数 454。
  - `min_per_district == 5`（对所有城市/区）。
  - 上海/深圳区覆盖数均为 8。

## 7. 运行规范（你要求的“以后每次都这么做”）
- 每次 topic 2484 有新的关键讨论/决策/验收结论：我都会把**新增内容**追加到本文件末尾，按：时间戳 → 结论 → 证据（命令/文件路径）→ 下一步。
- 限制说明：我无法自动回溯 Telegram 里未被转发/未在本 session 出现的更早聊天记录；如需补齐历史，请把关键段落引用/转发给我，我会一并纳入本文件。
