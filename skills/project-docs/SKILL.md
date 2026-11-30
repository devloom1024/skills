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

## 五类唯一所有者

每项信息只保留一个正文所有者，其余位置通过链接引用；源码与契约目录沿用项目技术栈约定，**不为凑齐目录结构预建空目录**：

| 信息类别 | 标准落位（按需建立） | 唯一正文职责 |
|---|---|---|
| 常驻工程规则 | 根与子树 `AGENTS.md`、`docs/AGENTS.md` | 直接声明全仓或子树常驻约束，提供条件化必读索引与真实常用命令入口 |
| 实现前目标设计 | `docs/design/`（完成后迁入 `archive/`） | 描述未实现或实施中的目标边界、模块协作、迁移策略与验收条件 |
| 正式契约来源 | `api/openapi/`、`proto/`、`db/migrations/` 等 | 拥有接口、协议、配置 Schema 或数据结构的机器可读权威定义，不手抄副本 |
| 当前系统事实 | `README.md`、`docs/`、模块旁 `README.md` | 仅用客观现在时描述已实现系统的当前组成、接口语义、用法与开发验证流程 |
| 历史决策理由 | `.agents/notes/`、`docs/adr/` 或 `docs/decisions/` | 保存重要技术选型背景、真实比较过的备选方案、取舍代价与推翻条件 |

## 按项目状态与任务选择流程

| 实际状态或任务 | 按需进入的场景流程 | 完成结果 |
|---|---|---|
| 尚无成体系文档，或从零启动新项目 | [初始化](references/scenarios/initialize.md) | 最小 `AGENTS.md` 行动入口、必要的目标设计、检查配置与按需增长结构 |
| 已采用项目中规划新子系统、模块或重大变更（实现前） | [设计文档规范](references/standards/design.md) + [维护](references/scenarios/maintain.md) | 状态明确的目标设计（`docs/design/`）、正式契约草案与验收边界 |
| 已有文档尚未符合本规范，或仍残留旧文档树 | [迁移](references/scenarios/migrate.md) | 有效信息迁入唯一所有者、引用与消费者修复、旧位置归档或清理 |
| 已完成采用，随开发同步更新或执行漂移检查 | [维护](references/scenarios/maintain.md) | 受影响范围内的规则、正式契约、当前参考、设计状态与决策记录一致 |

- **判断依据以实际内容为准**：存在未收敛旧树时，对应范围仍按迁移处理；日常局部开发只读取和更新本次触及的信息所有者，不擅自重组全仓，也不无条件预读无关规范。
- **区分只读分析与授权实施**：用户仅要求方案或审计时，输出目标结构、迁移映射或漂移清单；获得实施授权后再修改文件。环境可查明的事实先自行核实，真正阻塞实施的未决取舍集中向用户确认。

## 一跳按需参考索引（仅读取本次触及的叶子规范）

- **常驻规则与模板**：[AGENTS 规范](references/standards/agents.md) · [根指令模板](assets/templates/root-agents.md) · [文档规则模板](assets/templates/docs-agents.md)
- **写作风格与力度词**：[写作风格与表达规范](references/standards/writing-style.md)（起草新规范/长文档或校准力度词与文体边界时按需读取）
- **前置设计与正式契约**：[设计文档规范](references/standards/design.md) · [HTTP OpenAPI 契约](references/standards/api.md)（仅在涉及 HTTP OpenAPI 时读取）
- **决策记录（Adapter 模式）**：[决策记录与外部 Notes 接入](references/standards/notes.md)
- **当前系统文档（按受影响页面直读对应叶子）**：[docs 组织总览](references/docs/overview.md)（规划目录、可达性与预算时读取） · [架构](references/docs/architecture.md) · [子系统](references/docs/subsystems.md) · [模块 README](references/docs/module-readme.md) · [开发](references/docs/development.md) · [测试](references/docs/testing.md) · [Cookbook](references/docs/cookbook.md) · [用户文档](references/docs/user.md) · [工程规范](references/docs/project-standards.md) · [事故复盘](references/docs/postmortem.md)
- **自动检查与预算**：[文档检查器接入](references/tools/check-docs.md)

## 执行步骤

1. **确认边界与现状**：定位项目根目录、授权范围与用户约束；读取当前生效的 `AGENTS.md`、入口文档、相关设计、正式契约、源码、配置、测试与既有决策。
2. **锁定唯一所有者**：按上方职责表区分目标设计、正式契约、当前事实与决策理由归属。旧文档仅作线索，当前行为以源码和实际消费者为准；区分“未运行命令”“尚未实现”与“证据不足”。
3. **适配决策记录协议**：涉及重要技术取舍或建立决策机制时，按 [决策记录规范](references/standards/notes.md) 遵循三级适配器优先级——① 复用项目既有有效 ADR / RFC / Notes 体系；② 探测或经用户确认后接入推荐的外部 Notes Skill；③ 离线或不引入外部依赖时落地项目内自包含轻量 ADR，不静默自造冲突格式。
4. **实施更新与接入检查**：沿用项目既有主语言与有效约定更新受影响文档；按 [文档检查器接入](references/tools/check-docs.md) 复用已有工具或交付 `scripts/check_docs.py` 与 `docs/doc-rules.json`，连通本地与已有 CI 检查入口。
5. **在授权范围内验证**：运行适用的文档静态检查、契约校验与关联命令，如实区分已验证项与未执行项。

## 交付与采用状态

交付报告需说明：所选场景与范围、各类所有者的变更与双向链接、旧材料处置或合法例外、决策记录接入方式、实际运行的检查命令与结果、未验证范围及遗留项。

采用状态明确标注为**未采用**、**部分采用**或**已采用**。仍存在未处置旧文档树、关键阅读路径断链、未落实常驻文档预算与检查入口，或必要的决策记录机制悬空时，只能标记为**部分采用**。

当目标项目无等效检查工具时，交付 `scripts/check_docs.py` 并在项目根目录运行（临时只读审计可直接调用本 Skill 自带脚本）：

```sh
python3 scripts/check_docs.py . --config docs/doc-rules.json --json
```

静态检查仅覆盖必读入口、本地链接、占位符与篇幅预算，**通过静态检查不代替源码语义、正式契约与运行行为核对**。
