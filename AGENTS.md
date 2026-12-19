# Devloom Skills 仓库工程规则

本仓库维护面向 AI 编程助手的可复用工程 Skill，涵盖项目治理与编排内核（`project-docs`、`project-workflow`）、由工作流 YAML 自动生成的薄封装快捷入口（`wf-*`）、文档内容域（`system-design`、`system-reference`、`engineering-standards`、`project-guides`、`incident-postmortem`）及代码质量（`code-simplification`、`code-review`）。修改任何 Skill、参考文档或配套脚本时遵循以下常驻约束。

## Skill 结构与编写规范

- **包结构完整**：每个 Skill 位于 `skills/<name>/`，必须包含 `SKILL.md` 与 `agents/openai.yaml`；按需设置 `references/`、`assets/`、`scripts/`。
- **单 Skill 严格自包含**：任意 `skills/<name>/` 内的 Markdown 文件禁止使用指向其他 `skills/<other>/` 或逃逸本 Skill 目录的本地相对路径链接，确保单个 Skill 可独立安装运行。
- **Frontmatter 规范**：`SKILL.md` 的 `name` 必须与目录名完全一致；`description` 统一使用纯英文编写，同时包含正向触发场景（`Use when ...`）与负向边界（`Do not use ...`），避免中英混排或宿主内部调度器术语。
- **真正的一跳渐进式披露**：`SKILL.md` 控制在 120 行以内，内联高频核心骨架，并通过条件触发索引一跳指向 `references/` 叶子文件；**禁止在 `SKILL.md` 中要求所有模式无条件全量预读全部 `references/`，避免超过 2 跳的目录套娃**。
- **元数据同步**：修改 Skill 的职责范围或入口场景时，同次更新 `skills/<name>/agents/openai.yaml`（`display_name`、`short_description` 及引用 `$<name>` 的 `default_prompt`）与根 `README.md`。
- **正向表达与零语料泄漏**：优先编写清晰的正向执行判据，避免堆砌单评测题特化的琐碎禁令；**严禁在公开文档或脚本中残留内部评测集代号、草稿状态免责声明或本机绝对路径**。

## 配套脚本与外部依赖规范

- **零依赖标准库基线**：`skills/*/scripts/` 下的所有 Python 脚本必须支持 **Python 3.10+ 纯标准库直接运行**（无隐式联网）；若支持第三方库增强（如 `PyYAML`），缺失时必须平滑回退到标准库实现，不得因未建虚拟环境而直接失败。
- **原子 Skill 与工作流编排分层解耦**：除 `project-workflow` 及其生成的 `wf-*` 薄封装工作流入口外，其余原子 Skill（`project-docs`、5 个文档内容域、`code-simplification`、`code-review`）必须保持零 `pstack` 外部依赖耦合，确保单个 Skill 可离线纯粹运行；仅 `project-docs` 保留决策记录（ADR / Notes）目录协议适配器并提供项目内轻量 ADR 兜底。
- **工作流薄封装单一真相源**：内置工作流 YAML（`skills/project-workflow/assets/workflows/*.yml`）为唯一真相源，`skills/wf-*` 仅由 `skills/project-workflow/scripts/generate_workflow_skills.py --out skills --clean` 自动生成（仅含 `SKILL.md` 与 `agents/openai.yaml`，零 YAML 副本），禁止手工编辑生成产物；`scripts/lint_skills.py` 自动校验零漂移。
- **外部 Skill 统一收口与零僵尸项**：所有外部研发 Skill（如 `pstack`）的来源清单、按需选用说明与预检授权安装统一收口在 `project-workflow`（`assets/skills.yml` 与 `references/skill-registry.md`），不散落到原子 Skill 中；在 `assets/skills.yml` 登记的每个外部 Skill 都必须被至少一条内置工作流引用或在 `skill-registry.md` 中写明定制激活场景，由 `scripts/lint_skills.py` 自动校验。
- **可移植与交付一致**：目标项目交付脚本统一使用一致文件名（如 `scripts/check_docs.py`），不强绑单一外部仓库。

## 仓库维护与验证

维护 Skill、工作流及配套工具时，默认直接修改源文件，按变更的实际影响选择验证。工作流自身的维护可独立于被修改的工作流执行。

- 普通文档、提示词和模板由作者自检格式、引用与内容一致性。
- 修改工作流 YAML 时，校验配置和受影响的生成入口。修改生成器或解析器时，运行相关测试。
- 涉及重大执行语义、兼容性或公共脚本行为变更时，安排独立只读审核，并由同一审核员对后续整改做增量复验。

需要完整自检时，在仓库根目录运行：

```sh
python3 scripts/lint_skills.py
```
