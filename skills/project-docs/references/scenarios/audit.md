# 治理维护与漂移审计

先按[项目映射与生命周期声明](../core/check-docs.md#沿用项目目录与生成源)定位正文、保留策略与生成来源。实现状态与保留策略分开：默认长期设计原位维护并按状态与实现链接核验；未分类或冲突文档保留原位并标待核实；仅明确的一次性临时材料在有效信息有承接、引用已修复、授权明确时可清理。

适用于已完成采用项目的**开发后治理维护、设计生命周期与实现互链核验、预算与导航维护及范围漂移审计**。先读目标项目自身的 `AGENTS.md` 与 `docs/AGENTS.md`，局部开发只核查本次改动触及的文档范围，不借机发起全仓重写。

## 1. 变更影响路由（定位应同步的专项 Skill）

当代码、契约或流程变更后需要同步文档时，先按影响面确定唯一所有者并交由对应专项 Skill 更新正文：

| 变更影响面 | 唯一正文所有者 | 交由维护的 Skill |
|---|---|---|
| 系统组成、数据流、子系统语义或单模块用法配置 | `docs/architecture.md`、`docs/subsystems/`、模块 `README.md` | `system-reference` |
| HTTP API、RPC/Schema 或数据库结构变更 | `api/openapi/`、`proto/`、`db/migrations/` 等正式契约及校验入口 | `system-design` / 项目既有契约工具链 |
| 长期系统设计状态核对、原位维护或授权临时稿清理 | `docs/design/`（默认原位维护，不建 `archive/`） | `system-design` |
| 编码/评审红线或防错规则增删改 | `docs/standards/` 与相关 `AGENTS.md` 摘要 | `engineering-standards` |
| 环境准备、构建/测试命令、贡献教程或用户操作 | `docs/development.md`、`docs/testing.md`、`docs/cookbook/`、`docs/user/` | `project-guides` |
| 重大技术选型或旧决策推翻 | `.agents/notes/`、`docs/adr/` 或 `docs/decisions/` | 项目既有 ADR / `write-notes-like-deepseek` |
| 真实线上或研发事故机制与防复发 | `docs/postmortem/` | `incident-postmortem` |
| 文档增删移动、导航入口、常驻预算或检查脚本升级 | `AGENTS.md`、`docs/README.md`、`docs/doc-rules.json`、`scripts/check_docs.py` | 本 Skill（`project-docs`） |

纯内部重构未改变任何对外语义、配置、操作或架构边界时，无需凑数改文档。

## 2. 本 Skill 的四项核心治理动作

1. **设计生命周期、实现核对与受控清理核验**：实现状态与保留策略分开。默认长期设计（`retain`）在实现落地后原位维护：核对真实源码确认稳定事实已同步至 `system-reference` 与正式契约，原设计已更新实现状态、保留原因/备选取舍/约束与演进依据，并与实现、契约、ADR、追踪及验收记录互链（不建 `docs/design/archive/` 副本库）。未分类或存在声明/规则冲突的文档保留原位并标为 `待核实`（`needs-verification`）。仅当文档明确分类为一次性临时材料（`temporary`），且**有效信息已有承接、全仓引用与消费者已修复、清理授权明确**时，方可提示或执行清理。
2. **导航可达性与引用修复**：新增、重命名或删除受管文档时，同步更新根 `README.md`、`AGENTS.md`、`docs/README.md` 与跨文档引用，确保无孤立页。
3. **常驻预算与工具运行**：运行项目内已接入的检查入口（如 `python3 scripts/check_docs.py . --config docs/doc-rules.json --json` 及正式契约校验命令），不重复拷贝脚本；新增或移动常驻文档时同步 `docs/doc-rules.json`，超限时先纠偏归属、再精简重复，禁止排除受管正文消警。
4. **检查脚本升级**：升级项目内 `scripts/check_docs.py` 时，先比对本地定制修改，验证配置与 CI 退出码兼容后再更新来源记录。

## 3. 范围漂移审计要求

执行只读漂移审计时，逐项列出**文件路径、行号、失实或冲突证据、受影响读者与应承接修复的唯一所有者/Skill**，并严格区分三类结论：
- **已证实失实/断链/预算超限**：有明确源码、配置或 `check_docs.py` 输出佐证；
- **待核实缺口**：因缺少运行环境、凭据或集成服务而未能证实的命令与行为陈述，以及生命周期未分类或声明冲突需人工确认的 `待核实` 文档（保留原位不删除）；
- **可选结构改进**：非阻断的导航优化或归属精简建议。
