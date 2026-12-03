# Workflow YAML 格式契约

格式版本 `1`。YAML 仅声明任务编排，由 Agent 按 [执行契约](execution.md) 调度执行；校验脚本只验证静态结构。

## 文件与字段定义

默认建议存放在 `.agents/workflows/<name>.yml`（同样接受 `.yaml`，已有既定目录时沿用），可在根 `AGENTS.md` 中链接说明。文件须为单个 UTF-8（允许 BOM）YAML 文档，仅使用映射、列表、字符串、整数与小写布尔字面量 `true` / `false`；**禁止锚点（`&`）、别名（`*`）、合并键（`<<`）、显式类型标签（`!`）、Tab 缩进、重复键或多文档分隔**。文件大小上限为 1 MiB，条件嵌套不超过 8 层。

| 位置 | 字段 | 类型与约束 |
|---|---|---|
| 根 | `version` | 必需，整数 `1`（不接受字符串或布尔值） |
| 根 | `name` | 必需，`[a-z][a-z0-9_-]*` 标识符 |
| 根 | `description` | 可选，非空文本说明 |
| 根 | `steps` | 必需，非空有序步骤列表 |
| `step` | `id` | 必需，符合 `name` 规则且全流程唯一（循环子步 `id` 在循环内唯一且不得与外层步骤重名） |
| `step` | `name` | 可选，非空显示名称（支持中文） |
| `step` | `context` | 可选，枚举 `shared`（默认）或 `isolated`（仅允许用于普通技能步；循环步由内部子步各自声明） |
| `step` | `when` | 可选，省略表示到达该步时无条件执行 |
| `step` | `confirm` | 可选，人工确认门禁，枚举 `before`（执行前确认）或 `after`（产出后确认） |
| `step` | `confirm_prompt` | 可选，非空人工确认提示文本（仅当同步声明了 `confirm` 时允许） |
| `step` | `skills` | 与 `loop` 二选一互斥；普通技能步必需，非空有序 Skill 列表 |
| `step` | `loop` | 与 `skills` 二选一互斥；仅顶层步骤允许（禁止嵌套循环），结构化有界循环块 |
| `loop` | `max_iterations` | 必需，整数 `1`～`5`（不接受布尔值或超出上限） |
| `loop` | `until` | 必需，三值条件表达式，仅允许引用本 `loop.steps` 内定义的子步 `id` |
| `loop` | `steps` | 必需，非空有序普通技能步列表（子步 `when` 仅引用本循环内更早的子步） |
| `skills` 项 | `name` | 必需，环境可用 Skill 标识符（小写字母/数字/连字符，允许单层 `plugin:skill` 命名空间，禁止写文件路径） |
| `skills` 项 | `instruction` | 必需，非空阶段任务说明（推荐多行字面量块 `\|`） |

只接受上表列出的字段，未知或拼写错误字段在执行前报错拦截。不在 YAML 中扩展 Shell 命令字段；具体检查命令由对应 Skill 结合目标项目配置在当前授权内决定。

带人工确认门禁与结构化有界循环的最小示例：

```yaml
version: 1
name: design-and-review-loop
steps:
  - id: design
    name: 前置设计
    confirm: after
    confirm_prompt: 请确认设计方案与契约边界后再进入评审修复。
    skills:
      - name: system-design
        instruction: 起草目标设计与验收条件。
  - id: review_and_fix
    name: 评审与有界修复循环
    loop:
      max_iterations: 3
      until:
        step: review
        field: has_unresolved
        equals: false
      steps:
        - id: review
          context: isolated
          skills:
            - name: code-review
              instruction: 独立只读评审本轮净改动。
        - id: remediate
          when: {step: review, field: has_unresolved, equals: true}
          skills:
            - name: code-simplification
              instruction: 定向修复评审指出的未决问题。
```

## 条件表达式与三值逻辑

单条件固定包含 `step`、`field`、`equals` 三个字段，且 `step` 只能引用列表中排在前面的步骤：

```yaml
when:
  step: simplify
  field: changed
  equals: true
```

- `field` 支持：`status`、`changed`、`has_findings`、`has_unresolved`。
- `status` 的 `equals` 取值：`completed`、`skipped`、`blocked`、`failed`。
- 其余三个布尔字段的 `equals` 仅接受字面量 `true` 或 `false`（不接受 `"true"`、`yes`、`no`、`0`、`1` 或 `null`；运行时未知状态以 `null` 记录，但禁止用 `equals: null` 把未知证据当成正常分支放行）。

复合条件支持 `{all: [...]}`、`{any: [...]}` 与 `{not: <condition>}` 嵌套组合：

```yaml
when:
  all:
    - {step: simplify, field: changed, equals: true}
    - not:
        step: review
        field: has_unresolved
        equals: true
```

当被引用字段值为 `null`（未知）时，单条件求值为 `unknown`，按以下 Kleene 三值真值表传播：

| 运算符 | 求值为 `true` | 求值为 `false` | 求值为 `unknown` |
|---|---|---|---|
| `all` | 所有子项均为 `true` | 任一子项为 `false` | 无 `false` 且至少一项为 `unknown` |
| `any` | 任一子项为 `true` | 所有子项均为 `false` | 无 `true` 且至少一项为 `unknown` |
| `not` | 子项为 `false` | 子项为 `true` | 子项为 `unknown` |

例如 `all(false, unknown) -> false`，`any(true, unknown) -> true`。条件在到达该 step 时一次性求值：`true` 执行、`false` 跳过并继续评估后续步骤、`unknown` 则将该步记为 `blocked` 并终止流程。

## 校验方式

校验脚本支持 **Python 3.10+ 纯标准库直接运行**（内置严格子集解析器，完整覆盖上述 v1 语法及 JSON 兼容写法）；若当前 Python 环境已安装 `PyYAML 6`（见可选的 [requirements.txt](../requirements.txt)）或通过 `uv run` 调用（脚本已声明 PEP 723 元数据），会自动使用 `PyYAML` 执行校验：

```sh
python3 <skill-dir>/scripts/check_workflow.py <workflow.yml>
python3 <skill-dir>/scripts/check_workflow.py <workflow.yml> --resolve --json
python3 <skill-dir>/scripts/check_workflow.py --check-catalog <skill-dir>/assets/skills.yml --json
```

- **退出码**：`0` 表示结构合法（携带 `--resolve` 时还表示全部 Skill 均已本地就绪）；`1` 表示 workflow 或来源清单语法、字段或前向引用非法；`2` 表示文件不存在或读取失败；`3` 表示结构合法但 `--resolve` 检测到缺失 Skill（详情见 JSON `resolution` 字段）。
- **只读保证**：校验器（含 `--resolve` 与 `--check-catalog`）严格只读、无隐式联网，不修改任何文件、不执行安装命令、不执行 `instruction`，也不检查运行时环境授权。外部 Skill 来源清单与安装流程见 [外部 Skill 安装契约](skill-registry.md)。
