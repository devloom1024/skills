# 已采用项目：前置设计、随开发同步与漂移检查

适用于已完成采用后的新特性前置设计、开发后文档同步、范围漂移检查与规范升级。先读目标项目自身的 `AGENTS.md` 与本次改动直接关联的文档/契约，再仅按下方映射表选读受影响页面的对应规范。

## 1. 修改前读取与模式分流

- **先读项目上下文再动手**：从根及适用子树 `AGENTS.md` 定位受影响模块参考、正式契约和历史决策，理解既有约束与曾被否决的方案。若关键信息存在却无法从入口链到达，顺手修复导航路径。
- **区分前置设计与实现后同步**：
  - **规划新子系统、复杂模块或重大契约变更（实现前）**：按 [设计文档规范](../standards/design.md) 在 `docs/design/` 建立目标设计（状态标为 `draft` / `proposed` / `accepted`）并准备正式契约草案，**不提前改写描述现状的 `architecture.md` 或模块 `README.md`**。
  - **代码与契约已实现或变更后**：按下方映射仅读取并同步受影响的当前事实所有者，将已完成的设计收尾归档。
- **局部遇到旧文档树**：仅对受影响范围内的遗留旧文档按 [迁移](migrate.md) 收敛，不因普通功能开发擅自发起全仓重写；只读检查请求仅报告问题与证据。

## 2. 变更影响与同步所有者映射

| 变更内容 | 应同步的唯一所有者 | 按需读取的规范 |
|---|---|---|
| 实现前的目标边界、模块协作、迁移策略或验收标准 | `docs/design/` 活跃设计文档与正式契约草案 | [设计文档规范](../standards/design.md) |
| 已实现的系统组成、依赖方向、核心数据流与扩展点 | `docs/architecture.md` 及受影响下层导航 | [架构参考](../docs/architecture.md) |
| 跨模块类型、接口语义、状态机、失败恢复或兼容保证 | `docs/subsystems/` 与实际模块消费者说明 | [子系统参考](../docs/subsystems.md) |
| 单模块用法、配置项、默认值、资源与已知限制 | 模块旁 `README.md` | [模块参考](../docs/module-readme.md) |
| HTTP API、RPC/Schema 或数据库结构变更 | 对应正式契约（模块化 OpenAPI + bundle、Protobuf、SQL migration）及校验入口 | [HTTP API 契约](../standards/api.md) |
| 开发环境、构建启动命令或 CI 分工 | `docs/development.md` | [开发文档](../docs/development.md) |
| 测试层级、夹具隔离策略或验证命令 | `docs/testing.md` 与局部测试说明 | [测试文档](../docs/testing.md) |
| 贡献者操作流程 / 产品用户功能与界面 | `docs/cookbook/` / `docs/user/` 及配套样例资源 | [Cookbook](../docs/cookbook.md) · [用户文档](../docs/user.md) |
| 已采纳工程规范或领域防错规则的新增与调整 | `docs/standards/` 与相关 `AGENTS.md` 摘要 | [工程规范](../docs/project-standards.md) · [AGENTS 规范](../standards/agents.md) · [写作风格](../standards/writing-style.md) |
| 重要技术选型、取舍理由或旧决策推翻 | 项目的决策记录体系（既有 ADR、外部 Notes Skill 或项目内轻量 ADR） | [决策记录规范](../standards/notes.md) |
| 真实线上/研发事故机制与防复发改进 | `docs/postmortem/`，并将现行规则同步回对应所有者 | [事故复盘](../docs/postmortem.md) |
| 新增、重命名或移除常驻文档与导航页 | `docs/doc-rules.json` 预算配置、入链导航与全仓引用 | [docs 组织总览](../docs/overview.md#篇幅与自动检查) · [文档检查器](../tools/check-docs.md) |

纯内部重构未改变任何对外语义、配置、操作或架构边界时，无需凑数改文档。

## 3. 实施同步与设计归档

1. **更新事实所有者**：对照实际 diff、调用链与运行行为更新唯一所有者，完整说明前提条件、失败行为与兼容影响。
2. **完成设计归档闭环**：当 `docs/design/` 中的目标方案实现落地后，确认稳定事实已写入当前参考与正式契约、关键取舍已写入决策记录；随后将设计状态改为 `implemented`，补充实现链接与偏差说明并**移入 `docs/design/archive/`**（修复入链；若内容已被完整覆盖且无追溯价值可直接删除）。
3. **运行项目内检查**：日常直接使用项目已接入的检查入口（如 `python3 scripts/check_docs.py . --config docs/doc-rules.json --json` 及契约校验命令），不重复拷贝脚本；新增或移动常驻文档时同步更新预算配置，超限时先调整归属与精简重复。

## 4. 漂移检查与规范升级

- **漂移审计**：逐项列出文件路径、行号、失实或冲突证据、受影响读者及应更新的所有者；严格区分**已证实失实/断链**、**待源码或运行核实的缺口**与**可选结构改进**。
- **检查脚本与规范升级**：升级 `scripts/check_docs.py` 或外部 Notes 规范时，先比对项目本地定制修改，验证配置与 CI 退出码兼容后再更新来源记录，不盲目覆盖。
