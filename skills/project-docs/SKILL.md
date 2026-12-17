---
name: project-docs
description: >-
  Use when initializing engineering documentation governance for an empty project, migrating legacy
  documentation into a single-source-of-truth layout, managing root or subtree AGENTS.md structure,
  navigation, and budgets, or running scoped documentation drift audits with check_docs.py. Do not
  use for authoring detailed design proposals, system architecture references, coding standard
  policies, how-to guides, or incident postmortems directly when dedicated content skills apply.
---

# 项目文档治理与目录协议

定义并维护目标项目的**文档目录骨架、五类唯一所有者边界、`AGENTS.md` 常驻入口、导航可达性与自动体检闭环**。本 Skill 专注“容器协议与体检治理”，各专题文档的深度写作与调研方法论交由对应独立内容 Skill 承接。

先查项目 `AGENTS.md`、文档维护协议和[可选域映射与生命周期声明](references/core/check-docs.md#沿用项目目录与生成源)。项目既有路径、生命周期、写入权限和检查入口优先于下表及场景模板。实现状态与保留策略分开：默认长期设计原位维护，落地时核对实现并保留原因、备选取舍、约束与演进依据，与正式契约、现状参考、ADR、追踪和验收记录各司其职；未分类或冲突文档保留并标待核实；仅明确的一次性临时材料在有效信息有承接、引用已修复、授权明确时可清理。生成区块回到声明的源文件修改，保留独立验收依据。冲突时列出依据并暂停相关迁移或删除。

## 五类唯一所有者与内容 Skill 分工

每项信息只保留一个正文所有者，其余位置通过链接引用；**不为凑齐目录结构预建空目录**：

| 信息类别 | 标准落位（按需建立） | 唯一正文职责 | 专项内容 Skill 插槽 |
|---|---|---|---|
| 常驻工程规则 | 根与子树 `AGENTS.md`、`docs/AGENTS.md` | 全仓/子树常驻约束、条件化必读索引与真实命令入口 | 本 Skill（`project-docs`；规则条款由 `engineering-standards` 同步摘要） |
| 长期系统设计 | `docs/design/`（默认原位维护；实现状态与保留策略分离） | 跨模块、新系统或重大重构的目标边界、设计原因、备选取舍、约束与演进依据；落地时核对实现并互链参考、契约、ADR、追踪与验收记录（**不放单次任务执行计划，不建 `archive/` 副本库**） | `system-design` |
| 正式契约来源 | `api/openapi/`、`proto/`、`db/migrations/` 等 | 接口、协议、配置 Schema 或表结构的机器可读权威定义 | `system-design` / 项目既有契约工具链 |
| 当前系统与操作事实 | `README.md`、`docs/`、模块旁 `README.md` | 已实现系统组成与接口语义；开发/测试/Cookbook/用户指南；工程规范；事故复盘 | `system-reference`、`project-guides`、`engineering-standards`、`incident-postmortem` |
| 提案与长期决策记录 | `.agents/notes/`（推荐默认）或既有 `docs/decisions/` / `docs/adr/` | 难逆转技术选型的提案、备选方案代价、最终决策与推翻条件 | `write-notes-like-deepseek`（离线兜底为轻量 ADR） |

## 按项目状态选择治理场景

| 实际状态或任务 | 一跳进入的场景流程 | 核心交付 |
|---|---|---|
| 尚无成体系文档，或从零启动新项目 | [初始化建制](references/scenarios/initialize.md) | 最小 `AGENTS.md` 与 `docs/AGENTS.md`、导航骨架、检查脚本与决策记录协议 |
| 已有文档尚未收敛，或仍残留旧文档树 | [旧文档迁移](references/scenarios/migrate.md) | 盘点映射、信息归位、引用与消费者修复、旧位置清理 |
| 已采用项目的日常维护、预算维护与漂移审计 | [治理与漂移审计](references/scenarios/audit.md) | 导航可达性修复、设计生命周期与实现互链核验、待核实标记、预算维护与 `check_docs.py` 体检报告 |

## 一跳按需核心协议与模板

- **目录骨架与归属总览**：[目录与导航总览](references/core/overview.md)
- **常驻指令与模板**：[AGENTS 规范](references/core/agents.md) · [根指令模板](assets/templates/root-agents.md) · [文档规则模板](assets/templates/docs-agents.md)
- **通用表达基线**：[写作风格与表达规范](references/core/writing-style.md)（起草 `AGENTS.md` 或校准全局文档文体与力度词时按需读取）
- **内容插槽与决策记录适配**：[Skill 插槽与决策记录适配](references/core/adapters.md)（确定决策记录协议或路由本仓专项内容 Skill 时按需读取）
- **自动检查与篇幅预算**：[文档检查器接入](references/core/check-docs.md)

## 执行纪律

1. **先判边界与授权**：定位项目根目录、当前 `AGENTS.md` 与授权范围；只读审计请求不修改文件，局部开发不擅自发起全仓文档重写。
2. **严守容器职责**：核对五类所有者归属、导航可达性、设计文档状态与保留策略（未分类或冲突文档保留并标待核实，仅明确的一次性临时材料在有效信息有承接、引用已修复、授权明确时可清理）与 `docs/doc-rules.json` 预算；涉及大段设计论证、系统参考、规范条款、教程或复盘正文撰写时，按 [Skill 插槽与决策记录适配](references/core/adapters.md) 路由至对应专项 Skill。
3. **运行项目内检查**：目标项目无等效检查工具时交付 `scripts/check_docs.py` 与 `docs/doc-rules.json`；临时只读审计可直接运行本 Skill 自带脚本：
   ```sh
   python3 scripts/check_docs.py . --config docs/doc-rules.json --json
   ```
   静态检查覆盖必读入口、本地链接、占位符、篇幅预算及已声明的域、生成区块和可选 `lifecycle` 生命周期结构，**不代替源码语义与运行行为核对**。

## 交付与采用状态

报告所选场景与范围、骨架与导航变更、设计文档原位核对与待核实/授权清理处置、适配器接入情况、实际运行的检查命令结果与未验证边界，并明确标注采用状态（**未采用** / **部分采用** / **已采用**）。仍存在未收敛旧树、关键入口断链、未落实预算检查或必要决策入口悬空时，只能标记为**部分采用**。
