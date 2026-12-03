# 外部 Skill 来源清单与安装契约

目标项目的项目级依赖锁定直接复用 `npx skills` 原生维护的根目录 **`skills-lock.json`**，不要求目标项目额外手写维护第二套登记表。本 Skill 内部仅维护一份统一的来源清单 [assets/skills.yml](../assets/skills.yml) 供多条工作流共享：当目标项目首次运行内置或外部组合工作流、尚未在 `skills-lock.json` 中记录对应 Skill 时，按此清单解析来源并经授权安装；项目级安装完成后，`npx skills` 会自动将依赖写入目标项目的 `skills-lock.json`，后续团队协作即可直接沿用锁文件还原。

## 内置清单字段定义（`assets/skills.yml`）

文件须为单个 UTF-8（允许 BOM）YAML 文档，遵循与 [Workflow YAML 格式契约](workflow-format.md) 相同的严格子集（禁止锚点、别名、合并键、显式标签、Tab 缩进、重复键与多文档分隔，上限 1 MiB）。需要覆盖来源（如内网镜像）时，可通过 `--catalog <file>` 传入同格式文件。

| 位置 | 字段 | 类型与约束 |
|---|---|---|
| 根 | `version` | 必需，整数 `1`（不接受字符串或布尔值） |
| 根 | `skills` | 必需，映射（可为空 `{}`），key 为 workflow 引用的 Skill 标识符（与 `step.skills[].name` 规则一致） |
| `skills.<name>` | `source` | 必需，受控来源标识：GitHub 简写 `owner/repo` 或 `https://` 仓库地址（禁止空白、凭据段、参数前缀 `-`、`..` 及任何 Shell 元字符） |
| `skills.<name>` | `skill` | 可选，上游仓库中的 Skill 名称；省略时默认取 `<name>`（对 `plugin:skill` 取冒号后段） |
| `skills.<name>` | `ref` | 可选，Git 分支、标签或提交哈希（仅允许 `[A-Za-z0-9._/-]+`，禁止以 `-`、`/`、`.` 开头或包含 `..`）；若 `source` 已含 `/tree/` 或 `/-/tree/` 则不得重复声明 `ref` |
| `skills.<name>` | `install` | 可选，枚举 `single`（默认，安装单个 `--skill <skill>`）或 `all`（整包安装 `--skill '*'`，适用于含内部子 Skill 依赖的套件） |
| `skills.<name>` | `description` | 可选，非空文本说明，仅用于查阅 |

只接受上表字段。**禁止在清单中声明任意 Shell 命令字段**；安装命令始终由受控白名单参数拼装，避免清单沦为任意命令执行载体。

## 三层只读探测优先级

执行 `check_workflow.py <workflow.yml> --resolve --json` 时，脚本严格保持**只读、无联网**，按以下顺序分类流程引用的全部 Skill（含条件分支）：

1. **本地已安装（`available`）**：依次探测项目级目录（`.agents/skills/` 及常见 `.<host>/skills/`）与用户全局 Skill 目录（`~/.agents/skills/` 及常见宿主全局目录），找到可读的 `SKILL.md` 即视为就绪，不触发安装。
2. **目标项目 `skills-lock.json`（`lockfile`）**：本地未找到时，优先读取项目根目录 `skills-lock.json`（兼容 `skills.<name>.source` 及可选 `commit`），尊重项目已锁定的上游来源与版本。
3. **本 Skill 内置清单 `assets/skills.yml`（`catalog`）**：`skills-lock.json` 未命中时（或显式指定 `--catalog <file>` 时），查清单获取受控安装来源（传入 `--no-catalog` 可禁用兜底）。
4. **无来源缺失项（`missing_unknown`）**：上述来源均未命中，直接报告缺失并阻塞，提示用户先自行通过 `npx skills add <repo>` 安装（项目级安装后即自动写入 `skills-lock.json`）。

## 授权门禁与受控安装流程

检测到 `missing_installable` 且无 `missing_unknown` 时，按以下闭环补齐依赖：

1. **授权门禁（默认先确认，支持本轮显式授权直装）**：
   - **默认模式**：暂停执行，一次性展示缺失 Skill 清单、来源仓库、`ref`、来源层级（`lockfile` / `catalog`）与精确命令预览，请用户选择：① **项目级安装（推荐）**（落盘至 `.agents/skills/` 并自动更新 `skills-lock.json`，沙箱读取友好且便于团队复现）、② **全局安装**（`--global`，不改动当前仓库工作区）、③ **取消并阻塞**。
   - **显式授权模式**：若用户本次触发指令已明确授权自动补齐（例如“缺的 Skill 直接项目级安装”），且来源全部来自 `skills-lock.json` 或内置受控清单，可直接执行安装并在最终报告中如实列出所装条目与来源。
   - 若请求本身为纯草稿或仅做静态校验，不执行联网安装。
2. **受控命令拼装**：
   - 若缺失项全部命中目标项目 `skills-lock.json` 且选择项目级安装，可优先直接运行 `npx --yes skills install` 按锁文件精确还原；否则按去重后的命令列表执行：
     - `install: single`（默认）：`npx --yes skills add <target> --skill <skill> -y`
     - `install: all`（整包套件）：`npx --yes skills add <target> --skill '*' -y`
   - 当 `source` 为 GitHub `owner/repo`（或 `https://github.com/owner/repo`）且声明了 `ref` 时，`<target>` 自动展开为 `https://github.com/<owner>/<repo>/tree/<ref>`；全局安装追加 `--global`；已知当前宿主 ID 时可附加 `--agent <agent-id>`。
   - 网络受限、沙箱拦截联网或缺少 `npx` 时，如实报告失败原因与手动命令并阻塞。
3. **落盘复检与工作区起点隔离**：
   - 安装完成后**必须重新运行 `--resolve --json`**，确认 `missing_installable` 与 `missing_unknown` 均清零（退出码 `0`）。
   - **先完成依赖安装，再记录工作区起点**：项目级安装产生的 `.agents/skills/`、宿主软链与 `skills-lock.json` 属于前置环境准备，不得混入后续 workflow 步骤的 `changed` 判定；最终报告应单独列出本轮前置安装的 Skill 及其安装范围。
   - 进入 `context: isolated` 子会话时，将已解析的 `SKILL.md` 路径一并写入子 Agent 的客观输入包，避免子会话因索引缓存未刷新或全局目录受沙箱限制而找不到刚安装的 Skill。

## 定制工作流按需选用外部 Skill 参考表

内置的 6 条纯本仓工作流均零外部依赖；3 条联动研发流（`bug-fix-pstack`、`optimize-pstack`、`feature-dev-pstack`）已内置 `pstack` 核心补位（`how`、`why`、`tdd`、`architect`、`blast-radius`），其中 `optimize-pstack` 与 `feature-dev-pstack` 同步编入外部决策记录 Skill `write-notes-like-deepseek` 承接 `.agents/notes/` 写作与落地收口。以下已登记在 [assets/skills.yml](../assets/skills.yml) 中的可选外部 Skill **不强塞进默认工作流**，仅在使用本 Skill 为目标项目编写或扩展定制工作流、且确实命中对应场景时按需引入（写入 YAML 后即可由 `--resolve` 自动解析来源）：

| 定制场景 | 建议引入的外部 Skill | 典型编排位置与协同方式 |
| --- | --- | --- |
| 需求描述模糊、缺乏明确边界 | `sharpen` | 放在 `system-design` 之前，先收敛范围与验收边界，再配合 `confirm: after` 拍板 |
| 复杂状态机或协议流转设计 | `statechart` | 与 `system-design` 同阶段联动，梳理合法状态转移与异常边界 |
| 高风险架构选型多方案竞比 | `arena` | 放在 `system-design` 或 `architect` 之前，并跑对比多套候选方案 |
| 高危变更对抗压力评审 | `interrogate` | 放入 `context: isolated` 评审步，与 `blast-radius` / `code-review` 联合筛出实证缺陷 |
| 性能优化与压测基准核验 | `benchmark-checklist` | 放在优化前定基线（`confirm: after`）及优化后复测循环中，防止样本失真或假优化 |
| 事故教训/规范升级为自动门禁 | `correct` | 接在 `engineering-standards` 之后，将重复踩坑规则直接编码进 lint / CI 门禁 |
| 缺少或需校准端到端应用验证入口 | `create-verification-skill`、`maintain-verification-skill` | 作为独立一次性建制或周期校准步，为项目生成/更新专属 `verify-*` Skill |
| 长篇现状文档或操作指南去套话 | `unslop` | 放在 `system-reference` / `project-guides` 终稿前的可选润色步 |
| 显式串联外部决策记录（Notes） | `write-notes-like-deepseek` | 已内置编入 `optimize-pstack` 与 `feature-dev-pstack` 承接 `.agents/notes/`；在定制文档或专项工作流中也按需引用（项目已采用既有 ADR 时跳过） |
