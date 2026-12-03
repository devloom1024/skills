---
name: engineering-standards
description: >-
  Use when authoring, revising, or codifying adopted engineering standards, code review rules,
  defensive patterns, or AGENTS.md rule summaries backed by verifiable criteria. Do not use for
  documenting system architecture, writing how-to tutorials, or imposing unapproved personal style
  preferences.
---

# 工程规范与防错规则

将已采纳的团队约定、源码硬约束与重复踩坑教训沉淀为**极简、扫读优先、可检验的工程规范与防错规则**。**工具优先于文档**：能由架构约束、类型系统、Formatter、Linter、CI 或测试自动拦截的规则，优先编码进工具链，不在文档里重复手写。

## 强制力度分级标准

在 `docs/standards/` 手册条目行首使用分级标签，在正文中配合统一力度词，淘汰「尽量」「注意」「合理地」「遵循最佳实践」等无法判别的软词：

| 级别 | 规范条目行首标签 | 行内力度词（中 / 英） | 语义与执行要求 |
|---|---|---|---|
| **强制** | `【强制】` / `[MUST]` | `必须`·`禁止` / `MUST`·`MUST NOT` | 硬性约束；违反即判定不合规，仅允许已登记例外 |
| **强建议** | `【推荐】` / `[SHOULD]` | `应当`·`避免` / `SHOULD`·`SHOULD NOT` | 默认遵循；偏离须具备充分上下文依据 |
| **可选** | `【参考】` / `[MAY]` | `可以`·`可选` / `MAY`·`OPTIONAL` | 可选替代做法、经验参考或增强能力 |

## 按需加载参考与模板

- **规范组织、防错模式与代码正反例范例**：[项目开发与评审规范指南](references/standards-guide.md)
- **极简手册条目骨架**：[可检验规范条款模板](assets/templates/standard-rule.md)

## 可选外部增强（协议适配器，非前置依赖）

- **把重复纠错升级为结构化门禁**：当规则源自 Agent 或开发者反复犯错时，若环境已安装 `correct`，优先联动其按“架构 → 类型 → Lint/CI → 测试 → 文档”顺序将约束编码进仓库，再用本 Skill 在 `docs/standards/` 记录原因、例外与检查入口。

## 执行流程

1. **核实政策来源与工具边界**：仅收录来自用户明确指令、团队既有约定、源码硬约束、已采纳决策或真实事故复盘的要求；不将个人偏好或外部模板自动升级为项目政策。缩进、排序、简单语法等可由 Formatter/Linter 强制的风格直接配置工具，不手写进规范文档。遵循目标项目既有目录（默认 `docs/standards/`，防错规则归 `docs/standards/defensive-patterns/`）。
2. **按扫读优先格式编写条目**：采用**行首分级（`【强制】/【推荐】/【参考】`）+ 一句话铁律 + 简短说明（原因与例外）+ 检查入口 + 3～8 行最小代码正反例**（默认上下罗列，极短单行规则可选表格左右对比），用具体代码替代冗长的公文式纯文字判据。
3. **同步 `AGENTS.md` 摘要与导航**：需要每次会话常驻提醒的高频硬约束，以 1～2 行电报体摘要（正向替代做法优先）写入根或对应子树 `AGENTS.md` 并链接详细规范；简短且已由 `AGENTS.md` 完整表达的规则，不另建空页。
4. **核对冲突与验证**：若新旧规范或现行源码存在冲突，明确指出差异与处置建议，不悄悄放宽既有约束；若项目已接入 `scripts/check_docs.py` 或 lint 工具，运行校验并如实报告结果。

## 交付要求

说明规则来源与适用范围、新增或修订的条款路径、与 `AGENTS.md` 摘要及导航的同步情况、对应的自动检查入口（或人工判据）、实跑校验结果与尚未落地的门禁缺口。
