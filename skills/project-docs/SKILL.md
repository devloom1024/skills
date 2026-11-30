---
name: project-docs
description: >-
  Use when designing a new system or subsystem before implementation, initializing engineering
  documentation for an empty project, migrating legacy documentation into a single-source-of-truth
  structure, or maintaining AGENTS.md, formal contracts, docs, module references, and decision Notes
  after development. Also use for scoped documentation drift audits. Do not use for prose-only
  copyediting or to reorganize an entire repository during routine feature tasks.
---

# 项目工程上下文

让没有历史对话的人和 Agent 能快速定位**常驻工程规则、实现前目标设计、正式契约、当前系统事实与历史决策理由**，据此准确实现或修改系统，并在变更后保持同步。仅靠建好目录、写上版本号或跑过静态检查，不代表已完成采用。

## 按项目状态与任务选择入口

先读 [项目结构总则](references/standards/README.md) 明确各类信息的唯一所有者，再按实际任务进入对应流程：

| 实际状态或任务 | 执行流程 | 完成结果 |
|---|---|---|
| 尚无成体系文档，或从零启动新项目 | [初始化](references/scenarios/initialize.md) | 最小 `AGENTS.md` 行动入口、必要的目标设计、检查配置与按需增长结构 |
| 已采用项目中规划新子系统、模块或重大变更（实现前） | [设计文档规范](references/standards/design.md) + [维护](references/scenarios/maintain.md) | 状态明确的目标设计（`docs/design/`）、正式契约草案与验收边界 |
| 已有文档尚未符合本规范，或仍残留旧文档树 | [迁移](references/scenarios/migrate.md) | 有效信息迁入唯一所有者、引用与消费者修复、旧位置归档或清理 |
| 已完成采用，随开发同步更新或执行漂移检查 | [维护](references/scenarios/maintain.md) | 受影响范围内的规则、正式契约、当前参考、设计状态与决策记录一致 |

- **判断依据以实际内容为准**：不能仅因仓库写过采用声明就直接走维护；存在未收敛旧树时，对应范围仍按迁移处理。日常局部开发只更新受影响的信息所有者，不擅自重组全仓。
- **区分只读分析与授权实施**：用户仅要求方案或审计时，输出目标结构、迁移映射或漂移清单；获得实施授权后再修改文件。环境可查明的事实先自行核实，真正阻塞实施的未决取舍集中向用户确认。

## 一跳按需参考索引

根据本次实际触及的信息类型直接读取对应规范，避免逐层通读无关文件：

- **常驻规则与模板**：[AGENTS 规范](references/standards/agents.md) · [根指令模板](assets/templates/root-agents.md) · [文档规则模板](assets/templates/docs-agents.md)
- **写作风格与表达**：[写作风格与表达规范](references/standards/writing-style.md)（撰写或评审文档与开发规范时必读：力度用词、文体矩阵与反套话准则）
- **前置设计与正式契约**：[设计文档规范](references/standards/design.md) · [HTTP OpenAPI 契约](references/standards/api.md)（仅在项目包含 HTTP OpenAPI 时读取）
- **决策记录（Notes / ADR）**：[决策记录与外部 Notes 接入](references/standards/notes.md)
- **当前系统文档**：先读 [docs 总则](references/standards/docs/README.md)，再只读本次涉及的叶子规范：
  [架构](references/standards/docs/architecture.md) · [子系统](references/standards/docs/subsystems.md) · [模块 README](references/standards/docs/module-readme.md) · [开发](references/standards/docs/development.md) · [测试](references/standards/docs/testing.md) · [Cookbook](references/standards/docs/cookbook.md) · [用户文档](references/standards/docs/user.md) · [工程规范](references/standards/docs/project-standards.md) · [事故复盘](references/standards/docs/postmortem.md)
- **自动检查与预算**：[文档检查器接入](references/tools/check-docs.md)

## 执行步骤

1. **确认边界与现状**：定位项目根目录、授权范围与用户约束；读取当前生效的 `AGENTS.md`、入口文档、相关设计、正式契约（SQL / OpenAPI / Protobuf / Schema 等）、源码、配置、测试与既有决策。
2. **锁定唯一所有者**：按结构总则与选定场景，区分目标设计、正式契约、当前事实与决策理由的归属。旧文档仅作线索，当前行为以源码和实际消费者为准；区分“未运行命令”“尚未实现”与“证据不足”。
3. **处理决策记录协议**：按 [决策记录规范](references/standards/notes.md) 探测项目既有 ADR/Notes 约定或已安装的 `write-notes-like-deepseek` Skill；缺失时向用户提供外部 Skill 安装或项目内轻量 ADR 方案，不静默自造冲突格式。
4. **实施更新与接入检查**：沿用项目既有语言与有效约定完成文档更新；按 [文档检查器接入](references/tools/check-docs.md) 复用已有工具或交付 `scripts/check_docs.py` 与 `docs/doc-rules.json`，连通本地与已有 CI 检查入口。
5. **在授权范围内验证**：运行适用的文档静态检查、契约校验与关联命令，如实区分已验证项与未执行项。

## 决策记录适配（Adapter 模式）

决策理由与被否方案需要独立于当前参考保存，支持按以下优先级接入（详见 [决策记录规范](references/standards/notes.md)）：

1. **复用项目既有有效体系**：项目已有明确的 ADR / RFC / Notes 规范与目录时，保留其格式并打通与 `AGENTS.md`、`docs/` 的双向链接。
2. **推荐外部 Notes Skill**：无既有体系时，优先探测并复用环境已安装的 [write-notes-like-deepseek](https://github.com/czm15053/write-notes-like-deepseek/tree/main/skills/write-notes-like-deepseek)；未安装时询问用户选择「项目安装」「全局安装」「使用项目内轻量 ADR」或「暂不接入」，用户确认安装后再执行 `npx skills add`。
3. **离线与自包含兜底**：受限网络、非标准宿主或用户选择不引入外部依赖时，可在项目内建立职责等价的轻量决策记录并纳入版本管理，不因未安装特定外部仓库而阻塞项目上下文闭环。

## 交付与采用状态

交付报告需说明：所选场景与范围、各类所有者的变更与双向链接、旧材料处置或合法例外、决策记录接入方式、实际运行的检查命令与结果、未验证范围及遗留项。

采用状态明确标注为**未采用**、**部分采用**或**已采用**。仍存在未处置旧文档树、关键阅读路径断链、未落实常驻文档预算与检查入口，或必要的决策记录机制悬空时，只能标记为**部分采用**。

当目标项目无等效检查工具时，交付 `scripts/check_docs.py` 并在项目根目录运行：

```sh
python3 scripts/check_docs.py . --config docs/doc-rules.json --json
```

临时只读审计可直接调用本 Skill 自带的 `scripts/check_docs.py`。静态检查仅覆盖入口、本地链接、占位符与篇幅预算，**通过静态检查不代替源码语义、正式契约与运行行为核对**。
