# Workflow YAML 格式契约（v2）

格式版本 `2`。本 YAML 是**面向 AI 编程 Agent（如 Codex、Claude Code 等）的多 Skill 协作剧本**，声明阶段顺序、目标、必读 Skill、交付产物（`outputs`）、完成判据（`done_criteria`）、人工确认门禁、独立子会话复核与有界循环，由 Agent 按 [执行契约](execution.md) 调度；校验脚本仅验证静态结构。

## 文件与字段定义

默认建议存放在 `.agents/workflows/<name>.yml`（同样接受 `.yaml`，已有既定目录时沿用），可在根 `AGENTS.md` 中链接说明。文件须为单个 UTF-8（允许 BOM）YAML 文档，仅使用映射、列表、字符串、整数与小写布尔字面量 `true` / `false`；**禁止锚点（`&`）、别名（`*`）、合并键（`<<`）、显式类型标签（`!`）、Tab 缩进、重复键或多文档分隔**。文件大小上限为 1 MiB，条件嵌套不超过 8 层。

| 位置 | 字段 | 类型与约束 |
|---|---|---|
| 根 | `version` | 必需，整数 `2`（不接受字符串、布尔值或旧版 `1`） |
| 根 | `name` | 必需，`[a-z][a-z0-9_-]*` 标识符（建议与文件名保持一致，便于 `--workflow <name>` 按名定位） |
| 根 | `description` | 可选，非空文本说明 |
| 根 | `skill` | 可选，薄封装快捷 Skill 生成元数据映射，支持 5 个可选非空字符串字段：`name`（覆盖生成的 Skill 标识符，仅小写字母/数字/连字符）、`display_name`、`description`（`SKILL.md` frontmatter 英文触发描述）、`short_description`、`default_prompt`；省略时由生成脚本自动推导 |
| 根 | `steps` | 必需，非空有序步骤列表 |
| `step` | `id` | 必需，符合 `name` 规则且全流程唯一（循环子步 `id` 在循环内唯一且不得与外层步骤重名） |
| `step` | `name` | 可选，非空显示名称（支持中文） |
| `step` | `goal` | 可选（推荐），一句话说明本阶段核心目标 |
| `step` | `outputs` | 可选（推荐），非空字符串列表，声明本阶段必须产出的具体交付物 |
| `step` | `done_criteria` | 可选（推荐），非空字符串列表，声明本阶段完成前必须核验通过的具体判据 |
| `step` | `context` | 可选，枚举 `shared`（默认）或 `isolated`（仅允许用于普通技能步；循环步由内部子步各自声明） |
| `step` | `session` | 可选，枚举 `reuse`（循环内 `isolated` 默认：首轮创建、后续轮次复用同一独立子会话做增量复核）或 `fresh`（每轮重建）；**仅允许用于 `loop.steps` 内且声明了 `context: isolated` 的子步** |
| `step` | `when` | 可选，省略表示到达该步时无条件执行 |
| `step` | `confirm` | 可选，人工确认门禁，枚举 `before`（执行前确认）或 `after`（产出后确认） |
| `step` | `confirm_prompt` | 可选，非空人工确认提示文本（仅当同步声明了 `confirm` 时允许） |
| `step` | `skills` | 与 `loop` 二选一互斥；普通技能步必需，非空有序 Skill 列表 |
| `step` | `loop` | 与 `skills` 二选一互斥；仅顶层步骤允许（禁止嵌套循环），结构化有界循环块 |
| `loop` | `max_iterations` | 必需，整数 `1`～`5`，按包含首轮的总轮数计（不接受布尔值或超出上限） |
| `loop` | `until` | 必需，条件表达式，仅允许引用本 `loop.steps` 内定义的子步 `id` |
| `loop` | `steps` | 必需，非空有序普通技能步列表（子步 `when` 仅引用本循环内更早的子步，可声明 `goal`/`outputs`/`done_criteria`/`context`/`session`） |
| `skills` 项 | `name` | 必需，环境可用 Skill 标识符（小写字母/数字/连字符，允许单层 `plugin:skill` 命名空间，禁止写文件路径） |
| `skills` 项 | `instruction` | 必需，非空阶段边界说明（推荐多行字面量块 `\|`）；用于限定输入、范围与落位，**不替代目标 Skill 的 `SKILL.md` 与模板** |

只接受上表列出的字段，未知或拼写错误字段在执行前报错拦截。不在 YAML 中扩展 Shell 命令字段；具体构建、测试或检查命令由对应 Skill 结合目标项目配置在当前授权内决定。

独立审核整改循环以首个子步的 `has_unresolved == false` 为检查点，首步为 `context: isolated` 且使用 `session: reuse`。内置此类循环配置 `5`，自定义剧本沿用显式轮数，省略 `session` 仍按 `reuse` 执行。整改在审核之后，最多执行 `max_iterations - 1` 次。校验器核查字段与引用，具体复验、无进展停止及交付放行由 Agent 按[执行契约](execution.md#3-独立审核整改循环)处理。

带人工确认门禁和独立审核整改循环的 v2 示例：

```yaml
version: 2
name: design-and-review-loop
steps:
  - id: design
    name: 前置设计
    goal: 明确目标边界、备选取舍与正式契约草案。
    confirm: after
    confirm_prompt: 请确认设计方案与契约边界后再进入评审修复。
    outputs:
      - docs/design/ 下的目标设计草案与验收条件
    done_criteria:
      - 实读 system-design 及模板，未提前改写现状参考文档
      - 明确列出需用户拍板的取舍项
    skills:
      - name: system-design
        instruction: 起草目标设计与验收条件。
  - id: review_and_fix
    name: 评审与有界修复循环
    goal: 在独立视角下核查改动并收敛已证实缺陷。
    loop:
      max_iterations: 5
      until:
        step: review
        field: has_unresolved
        equals: false
      steps:
        - id: review
          context: isolated
          session: reuse
          done_criteria:
            - 首轮完整核查正确性、规范符合性与验证有效性
            - 后续由同一评审员核销问题清单并复核修复影响范围
          skills:
            - name: code-review
              instruction: 独立只读评审本轮净改动。
        - id: remediate
          when: {step: review, field: has_unresolved, equals: true}
          skills:
            - name: code-simplification
              instruction: 按问题 ID 定向修复未结阻断并补齐回归证据。
```

## 条件表达式与门控规则

单条件固定包含 `step`、`field`、`equals` 三个字段，且 `step` 只能引用列表中排在前面的步骤：

```yaml
when:
  step: simplify
  field: changed
  equals: true
```

- `field` 支持：`status`、`changed`、`has_findings`、`has_unresolved`。
- `status` 的 `equals` 取值：`completed`、`skipped`、`blocked`、`failed`。
- 其余三个布尔字段的 `equals` 仅接受字面量 `true` 或 `false`（不接受 `"true"`、`yes`、`no`、`0`、`1` 或 `null`；运行时未知状态以 `null` 记录，禁止用 `equals: null` 把未知证据当成正常分支放行）。
- **避免滥用 `has_unresolved == false` 锁死流程**：只读盘点/规划步骤发现的待迁移或待修复项属于**下游输入**；若流程意在用户确认盘点方案后立即推进，下游应使用 `{step: <plan_step>, field: status, equals: completed}`，将 `has_unresolved == false` 留给真正需要“清零才能放行”的评审/验收门禁。

复合条件支持 `{all: [...]}`、`{any: [...]}` 与 `{not: <condition>}` 嵌套组合。当被引用字段值为 `null`（未知）时，单条件求值为 `unknown`，按三值逻辑传播（`all` 遇 `false` 得 `false`，无 `false` 含 `unknown` 得 `unknown`；`any` 遇 `true` 得 `true`，无 `true` 含 `unknown` 得 `unknown`；`not(unknown) -> unknown`）。条件求值为 `true` 时执行、`false` 时跳过、`unknown` 时将本步记为 `blocked` 并终止流程。

## 校验、查询与快捷 Skill 生成

校验与生成脚本均支持 **Python 3.10+ 纯标准库直接运行**（内置严格子集解析器，完整覆盖 v2 工作流与 v1 外部来源清单语法及 JSON）；若环境已安装 `PyYAML 6`（见可选 [requirements.txt](../requirements.txt)）或通过 `uv run` 调用，会自动使用 `PyYAML` 校验：

```sh
# 静态校验与依赖预检（支持文件路径或 --workflow <name> 按名查找：项目 .agents/workflows/ 优先于内置）
python3 <skill-dir>/scripts/check_workflow.py <workflow.yml>
python3 <skill-dir>/scripts/check_workflow.py --workflow <name> --resolve --json
python3 <skill-dir>/scripts/check_workflow.py --list-workflows --json
python3 <skill-dir>/scripts/check_workflow.py --check-catalog <skill-dir>/assets/skills.yml --json

# 从自定义或内置工作流生成薄封装快捷 Skill（wf-<name>，仅含 SKILL.md 与 agents/openai.yaml）
python3 <skill-dir>/scripts/generate_workflow_skills.py .agents/workflows --out .agents/skills
python3 <skill-dir>/scripts/generate_workflow_skills.py --out <skills-dir> --check
```

- **退出码（`check_workflow.py`）**：`0` 表示结构合法（携带 `--resolve` 时还表示全部 Skill 均已本地就绪；`--list-workflows` 成功列举时亦返回 `0`）；`1` 表示 workflow 或来源清单语法、字段或前向引用非法；`2` 表示文件不存在、按名查找未命中或读取失败；`3` 表示结构合法但 `--resolve` 检测到缺失 Skill（详情见 JSON `resolution` 字段）。
- **只读保证**：`check_workflow.py` 及 `generate_workflow_skills.py --check` 严格只读、无隐式联网，不修改任何文件、不执行安装命令、不执行 `instruction`。外部 Skill 来源清单（仍为 `version: 1`）与安装流程见 [外部 Skill 安装契约](skill-registry.md)。
