# Devloom Skills

面向 AI 编程助手的可复用工程 Skill 套件，按研发全生命周期划分项目治理、文档内容域、代码质量与工作流编排；每个 Skill 严格自包含，可按需单独安装或搭配外部 Skill 组合使用。

## Skills

### 项目治理与编排

| Skill | 介绍 |
| --- | --- |
| [project-governance](skills/project-governance/SKILL.md) | 复用或初始化 PR 模板、Bug / Feature / Task 表单、贡献指南和仓库协作规范，支持项目自定义字段、单一版本源、Keep a Changelog 与 Release Notes 预览。 |
| [project-docs](skills/project-docs/SKILL.md) | 支持[原位文档域、可选生命周期声明与生成区块映射](skills/project-docs/references/core/check-docs.md#沿用项目目录与生成源)，定义五类唯一所有者与 `AGENTS.md` 常驻规则，覆盖空项目初始化、旧文档树迁移、导航与篇幅预算漂移审计，并交付可移植的 `check_docs.py` 检查脚本。 |
| [project-workflow](skills/project-workflow/SKILL.md) | 面向 AI 编程 Agent（如 Codex、Claude Code）的 v2 多 Skill 协作工作流运行时内核：定义 YAML 语法与执行硬纪律（阶段交付物、完成判据、确认门禁、`context: isolated` + `session: reuse` 控本、有界循环与外部 Skill 预检授权安装），并提供可用工作流动态查询（`--list-workflows`）、按名解析（`--workflow <name>`）与薄封装快捷 Skill 生成脚本（`generate_workflow_skills.py`）。 |

### 工作流快捷入口（薄封装，由 YAML 自动生成）

以下 `wf-*` Skill 均由 `project-workflow/scripts/generate_workflow_skills.py` 从 `skills/project-workflow/assets/workflows/*.yml` 自动生成，仅包含极薄的激活委托（零 YAML 副本），方便在各 Agent 中通过 `/wf-<name>` 一键触发；若目标项目在 `.agents/workflows/<name>.yml` 放置了同名定制版，触发时将自动优先加载项目覆写版。目标项目自定义的工作流也可用同一脚本生成本地 `/wf-*` 入口。

六条内置独立审核整改循环最多五轮，包含一次完整审核和最多四次整改复验。由同一只读评审员核对问题清单与修复影响范围，阻断清零即通过。

| Skill | 对应剧本 | 介绍 |
| --- | --- | --- |
| [wf-docs-init](skills/wf-docs-init/SKILL.md) | `docs-init` | 零外部依赖：项目文档初始化、初始现状与指南补齐及体检。 |
| [wf-docs-migrate](skills/wf-docs-migrate/SKILL.md) | `docs-migrate` | 零外部依赖：旧文档树盘点、分步高保真迁移、独立复核与受控收尾。 |
| [wf-docs-audit](skills/wf-docs-audit/SKILL.md) | `docs-audit` | 零外部依赖：独立视角文档漂移审计、确认范围与有界修复复检。 |
| [wf-code-cleanup](skills/wf-code-cleanup/SKILL.md) | `code-cleanup` | 零外部依赖：保义务代码简化配合独立评审与有界修正循环。 |
| [wf-release](skills/wf-release/SKILL.md) | `release` | 核验版本、变更记录及同一候选的交付证据，输出本地 Release Notes 预览。实际发布另行授权。 |
| [wf-pr-delivery](skills/wf-pr-delivery/SKILL.md) | `pr-delivery` | PR 合并前独立代码评审、现状文档同步与治理体检。获授权执行 GitHub PR 交付时，可用 `gh` [统一等待必验检查](skills/project-workflow/references/execution.md#github-pr-检查等待)。 |
| [wf-incident-to-standards](skills/wf-incident-to-standards/SKILL.md) | `incident-to-standards` | 零外部依赖：证据驱动事故复盘、人工确认后沉淀工程规范与 `AGENTS.md` 摘要。 |
| [wf-bug-fix-pstack](skills/wf-bug-fix-pstack/SKILL.md) | `bug-fix-pstack` | 联动 `pstack`：根因排查与历史考古、TDD 复现修复、独立爆炸半径与评审闭环。 |
| [wf-optimize-pstack](skills/wf-optimize-pstack/SKILL.md) | `optimize-pstack` | 联动 `pstack` + Notes：存量模块轻量摸底、方案确认、TDD 改造与独立复核闭环。 |
| [wf-feature-dev-pstack](skills/wf-feature-dev-pstack/SKILL.md) | `feature-dev-pstack` | 联动 `pstack` + Notes：新功能探索定形、设计确认、TDD 实现、独立复核闭环与文档收尾。 |

### 文档内容域（按研发阶段与单一真相源分工）

| Skill | 介绍 |
| --- | --- |
| [system-design](skills/system-design/SKILL.md) | 面向跨模块、新系统或重大重构的长期系统设计（`docs/design/`）、备选方案取舍与正式契约草案（含模块化 HTTP OpenAPI）；实现状态与保留策略分开，默认长期设计原位维护并核对实现与互链，未分类或冲突文档保留并标待核实，仅明确的一次性临时材料在承接、引用修复且获授权后可清理（不建 `archive/` 副本库，不把单次任务执行方案塞入 `docs/design/`）。 |
| [system-reference](skills/system-reference/SKILL.md) | 对照真实源码与契约维护已实现系统现状文档：`docs/architecture.md`、`docs/subsystems/` 与模块旁 `README.md`。 |
| [engineering-standards](skills/engineering-standards/SKILL.md) | 提炼可检验的工程规范与防错模式（`docs/standards/`、`defensive-patterns/`），采用 RFC 2119 分级力度词并同步核心摘要至 `AGENTS.md`。按项目技术栈提炼可验证的语言与测试工程规范。 |
| [project-guides](skills/project-guides/SKILL.md) | 撰写经核实的步骤导向操作文档：`docs/development.md`、`docs/testing.md`、`docs/cookbook/` 与 `docs/user/`。 |
| [incident-postmortem](skills/incident-postmortem/SKILL.md) | 以证据驱动方式撰写 `docs/postmortem/` 事故复盘，严格区分已证实事实、推测与未知边界，并产出可验证防复发措施。 |

### 代码质量

| Skill | 介绍 |
| --- | --- |
| [code-simplification](skills/code-simplification/SKILL.md) | 依据实际调用与净维护成本识别简化机会，保护公开契约，在授权范围内实施并验证。 |
| [code-review](skills/code-review/SKILL.md) | 默认严格只读的快照代码评审，报告有确凿证据的缺陷、规范不符合、验证缺口与设计建议。复核模块依赖、语言实践、API 生命周期、测试工程、可维护性及正确性。 |

## 可选外部 Skill 搭配（统一收口于 `project-workflow`，非前置依赖）

**推荐从基础功能起步**：本仓全部 9 个原子 Skill 均零 `pstack` 外部耦合，7 条纯本仓工作流（文档治理：`docs-init`、`docs-migrate`、`docs-audit`；质量与复盘：`code-cleanup`、`pr-delivery`、`release`、`incident-to-standards`）均**无需外部 Skill、开箱即用**；外部 `pstack` Skill 统一由 `project-workflow` 管理来源清单与按需授权安装，不会强塞进原子 Skill 或全量预装：

- **决策记录（外部 Notes 专项插槽）**：`write-notes-like-deepseek`（`czm15053/write-notes-like-deepseek`）作为本套体系专属的 `.agents/notes/` 写作与生命周期收口 Skill（不重复造轮子），由 `project-docs` 保留适配入口并已直接编入 `optimize-pstack` / `feature-dev-pstack`；已有 `docs/decisions/` / `docs/adr/` 优先沿用，离线或未安装外部 Skill 时回退项目内轻量 ADR 兜底，同一项目不并存两套。
- **可选 `pstack` 专项补位**（来自 `backnotprop/pstack`，统一在 `project-workflow` 中编排或定制选用）：
  - 研发流核心补位：`how` / `why`（代码走查与历史考古）、`tdd`（测试驱动实现与修复）、`architect`（接口与形态定形）、`blast-radius`（高危变更实跑影响分析）；
  - 定制工作流按需扩展：`sharpen`（需求去歧义）、`statechart`（复杂状态机建模）、`arena`（方案竞比）、`benchmark-checklist`（性能基准核验）、`create-verification-skill` / `maintain-verification-skill`（生成与维护项目专属运行验证 Skill）、`correct`（把规范升级为 lint/CI 门禁）、`interrogate`（对抗评审）、`unslop`（文档去套话）。

## 安装

通过 `npx skills` 安装，在交互中选择所需 Skill、agent 和安装范围：

```sh
npx skills add devloom1024/skills
```

## 开发与自检

修改 `skills/project-workflow/assets/workflows/*.yml` 后，先重新生成薄封装工作流 Skill（严禁手工编辑 `skills/wf-*`）：

```sh
python3 skills/project-workflow/scripts/generate_workflow_skills.py --out skills --clean
```

修改 Skill 文档、工作流示例或配套脚本后，在仓库根目录运行零依赖自检套件（校验 Frontmatter、`openai.yaml` 同步、1 跳渐进披露、生成物零漂移、单 Skill 相对链接隔离、本地链接与标题锚点、语料泄漏及脚本回归测试）：

```sh
python3 scripts/lint_skills.py
```
