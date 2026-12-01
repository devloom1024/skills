# Devloom Skills

面向 AI 编程助手的可复用工程 Skill 套件，按研发全生命周期划分项目治理、文档内容域、代码质量与工作流编排；每个 Skill 严格自包含，可按需单独安装或搭配外部 Skill 组合使用。

## Skills

### 项目治理与编排

| Skill | 介绍 |
| --- | --- |
| [project-docs](skills/project-docs/SKILL.md) | 定义项目文档目录协议、五类唯一所有者与 `AGENTS.md` 常驻规则，覆盖空项目初始化、旧文档树迁移、导航与篇幅预算漂移审计，并交付可移植的 `check_docs.py` 检查脚本。 |
| [project-workflow](skills/project-workflow/SKILL.md) | 按 YAML 工作流串联多个内外部 Skill，支持三值条件路由、独立子会话评审与有界修复闭环（内置 3 条纯本仓流：`code-cleanup`、`pr-delivery`、`incident-to-standards`，以及 2 条联动 `pstack` 研发流：`bug-fix-pstack`、`feature-dev-pstack`）。 |

### 文档内容域（按研发阶段与单一真相源分工）

| Skill | 介绍 |
| --- | --- |
| [system-design](skills/system-design/SKILL.md) | 实现前目标设计（`docs/design/`）、备选方案取舍、正式契约草案（含模块化 HTTP OpenAPI）与实现后归档交接；严禁提前改写现状文档。 |
| [system-reference](skills/system-reference/SKILL.md) | 对照真实源码与契约维护已实现系统现状文档：`docs/architecture.md`、`docs/subsystems/` 与模块旁 `README.md`。 |
| [engineering-standards](skills/engineering-standards/SKILL.md) | 提炼可检验的工程规范与防错模式（`docs/standards/`、`defensive-patterns/`），采用 RFC 2119 分级力度词并同步核心摘要至 `AGENTS.md`。 |
| [project-guides](skills/project-guides/SKILL.md) | 撰写经核实的步骤导向操作文档：`docs/development.md`、`docs/testing.md`、`docs/cookbook/` 与 `docs/user/`。 |
| [incident-postmortem](skills/incident-postmortem/SKILL.md) | 以证据驱动方式撰写 `docs/postmortem/` 事故复盘，严格区分已证实事实、推测与未知边界，并产出可验证防复发措施。 |

### 代码质量

| Skill | 介绍 |
| --- | --- |
| [code-simplification](skills/code-simplification/SKILL.md) | 依据实际调用与净维护成本识别简化机会，保护公开契约，在授权范围内实施并验证。 |
| [code-review](skills/code-review/SKILL.md) | 默认严格只读的快照代码评审，报告有确凿证据的缺陷、规范不符合、验证缺口与设计建议。 |

## 可选外部 Skill 搭配（协议适配器，非前置依赖）

各 Skill 均可离线独立运行；若目标环境已安装以下外部 Skill，可按适配器约定无缝协同：

- **决策记录**：`write-notes-like-deepseek`（与 `project-docs`、`system-design` 协同，缺失时支持复用既有 ADR 或项目内轻量 ADR）。
- **可选 `pstack` 专项补位**：`how` / `why`（代码走查与历史考古）、`architect` / `arena`（复杂接口定形与方案竞比）、`create-verification-skill`（生成项目专属运行验证 Skill）、`correct`（把规范升级为 lint/CI 门禁）、`blast-radius` / `interrogate`（高危变更实跑影响分析与对抗评审）、`unslop`（文档去套话）。

## 安装

通过 `npx skills` 安装，在交互中选择所需 Skill、agent 和安装范围：

```sh
npx skills add devloom1024/skills
```

## 开发与自检

修改 Skill 文档、工作流示例或配套脚本后，在仓库根目录运行零依赖自检套件（校验 Frontmatter、`openai.yaml` 同步、1 跳渐进披露、单 Skill 相对链接隔离、本地链接与标题锚点、语料泄漏及脚本回归测试）：

```sh
python3 scripts/lint_skills.py
```
