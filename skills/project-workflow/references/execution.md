# 执行、交付判据与阶段结果

与 [Workflow YAML 格式契约](workflow-format.md) 配合使用。本工作流面向 AI 编程 Agent（如 Codex、Claude Code 等）执行：Agent 在当前会话内推进阶段、实读对应 Skill、核验 `outputs` 与 `done_criteria`，不在目标仓库生成临时状态库。

## 面向 Agent 的核心执行原则

1. **前置依赖就绪后再记录起点**：若预检阶段按 [外部 Skill 安装契约](skill-registry.md) 经授权补齐了外部 Skill，须在安装与二次 `--resolve` 复检完成后，再记录授权范围、YAML 内容与涉及文件的初始状态（区分用户既有未提交改动、前置安装产物与本轮工作流步骤产物），避免 `.agents/skills/` 或 `skills-lock.json` 污染后续 `changed` 判定。不使用 `git reset` / `stash` 改动用户工作区；本地 Git 查询统一使用只读无锁参数（`git --no-optional-locks -c diff.autoRefreshIndex=false` 及 `--no-ext-diff --no-textconv`）。
2. **强制实读目标 Skill 与模板（不凭记忆或 `instruction` 缩写执行）**：
   - 每次调用某步列出的 Skill 前，**必须实际读取该 Skill 已安装的 `SKILL.md` 及本次任务命中的按需参考和模板**。
   - YAML 中的 `instruction` 只定义本阶段边界、输入来源与目标落位，**绝不覆盖原 Skill 的写作规范、模板结构、保真要求与校验方法**。
3. **以 `outputs` 与 `done_criteria` 驱动完成判定**：
   - 执行本步前先通读 `goal`、`outputs` 与 `done_criteria`，将其作为本阶段执行清单；
   - 本步结束前逐条核验每项 `outputs` 是否真实落盘、每条 `done_criteria` 是否有可核查证据（源码核对、对照原文档、实跑命令等）；
   - **禁止以“静态检查工具退出码为 0”替代语义、保真度或存量重构的 `done_criteria` 核验**；未达标项不得强行勾选通过，须保留 `has_unresolved: true`。
4. **`context: shared` 与 `context: isolated` 调度**：
   - **`shared`（默认）**：在当前主会话中依次加载并应用该步各 Skill，延续任务目标、授权边界、已确认映射、保留义务与未验证范围。
   - **`isolated`（独立子会话）**：当步骤声明 `context: isolated` 且宿主支持子 Agent 工具时，为该步启动干净的子 Agent 会话。主 Agent 仅传入**客观输入包**（目标仓库路径、该步已解析的 `SKILL.md` 路径、基准版本/本轮改动文件清单、需核查的 `outputs`/`done_criteria`、授权边界与该步 `instruction`），**不灌入前序写作者的主观辩解**，以消除“自己写完自己审”的确认偏误和长上下文压缩偷懒。宿主不支持子 Agent 时降级为 `shared` 并在交付报告标明 `shared (fallback)`。
5. **步长控制与编排纪律**：编写或裁剪工作流时，单个 `shared` 步骤应聚焦单一关注点（例如将「治理骨架重建」「存量规范重构」「现状/设计迁移」「操作指南归位」拆步执行），避免把多个大规模写盘 Skill 打包在同一轮上下文中导致质量退化。

## 阶段结果

每个 step 执行完毕后，结算四项运行时结果用于下游 `when` 路由与最终报告（非 YAML 静态字段）：

| 结果字段 | 取值与判定规则 |
|---|---|
| `status` | `completed`：本步要求的盘点、评审或实施已正常走完并得出结论（允许带有评审发现）；`skipped`：`when` 判定为 `false` 未执行；`blocked`：缺少必要前置条件、授权或 `when` 求值为 `unknown`；`failed`：执行异常或核心任务未能完成 |
| `changed` | 本步结束时相对**本步起点**，授权范围内是否存在归属本步的净文件变更（`true` / `false`，无法确认归属时为 `null`） |
| `has_findings` | 本步至少一个 Skill 识别出需处理的实质问题（已证实缺陷、规范违反、失实漂移或缺失交付）时为 `true`；检查范围内确认无问题为 `false`，证据不足为 `null` |
| `has_unresolved` | 本步结束交接时，是否存在**阻碍后续放行或尚未核销的未决问题**：<br>• **盘点 / 规划 / 设计步**：已产出的待办映射或待实施清单属于下游输入，经用户确认后即可进入实施，**不因“存在待迁移项”而标为 `has_unresolved=true`**；仅当存在“无法继续的阻塞缺口（如关键事实未知、核心决策未拍板）”时才标 `true`。<br>• **实施 / 评审 / 复核步**：任一 `done_criteria` 未满足、存在已证实缺陷或规范未达标且尚未修复时为 `true`；全部修复并经核验清零时为 `false`，无法证实为 `null`。 |

- **多 Skill 合并规则**：同一 step 内任一 Skill `failed` / `blocked` 则整步立即以该状态终止；`changed` 对比整步起点与终点；`has_findings` 任一为 `true` 即 `true`（无 `true` 但含 `null` 则 `null`）；`has_unresolved` 按各项待核销问题与 `done_criteria` 逐项核销，只有后序 Skill 给出真实修复或复核证据才能清零。
- **跳过与未到达步骤**：因 `when=false` 跳过的步骤记为 `status=skipped, changed=false, has_findings=null, has_unresolved=null`；因前序失败/阻塞而未到达的步骤仅标为“未执行”。

## 确认门禁与有界循环

### 1. 人工确认门禁（`confirm`）

- **`confirm: before`**：在 `when` 求值为 `true` 后、执行该步前暂停，向用户展示本步目标、`outputs`、`confirm_prompt`（若有）及预期影响；用户同意后继续，拒绝则记 `blocked` 并终止。
- **`confirm: after`**：在本步产出阶段性成果（如盘点映射表、根因报告、目标设计、事故复盘）后暂停，呈现关键结论、产物路径与待拍板点，等待三种回复之一：
  1. **确认继续**：按用户拍板结果更新约束，结算本步并进入后续步骤；
  2. **提出修改意见**：原地修订本步产物并重新核验，再交由用户确认；
  3. **终止流程**：保留当前产物与报告，流程安全结束（未到达步骤记为“未执行”）。
- **免确认授权边界**：仅当用户本轮触发指令明确要求“跳过中间确认一路执行”且总授权覆盖后续写盘范围时，方可直通 `confirm: after`；未获明确授权时严禁跳过门禁。

### 2. 结构化有界循环（`loop`）

对于包含 `loop: {max_iterations, until, steps}` 的步骤，按以下严格规则执行（`i = 1 .. max_iterations`）：

1. **逐轮执行与提前收敛点**：每轮按序执行 `loop.steps`；到达 **`until` 所引用最晚子步完成时**，立即求值 `until`：
   - **`true`**：循环成功收敛，立即退出当前轮及整个循环（不再执行后续修复子步）。
   - **`unknown`**：立即将本循环步记为 `blocked` 并终止整个工作流。
   - **`false` 且 `i == max_iterations`（最后一轮）**：**不再执行该检查点之后会修改文件的子步**，避免留下未经下一轮独立复核的裸改动；循环安全终止并如实保留 `has_unresolved`。
   - **`false` 且 `i < max_iterations`**：继续执行本轮剩余子步（例如定向修复），随后进入第 `i + 1` 轮。
2. **无进展熔断（No-Progress Guard）**：若当前轮 `until` 为 `false`，且本轮后续修复子步执行完毕后**既无净改动（`changed: false`）也未消减未决问题**，立即提前终止循环并保留 `has_unresolved: true`。
3. **循环步外层汇总**：任一子步 `failed` / `blocked` 或 `until` 为 `unknown` 时立即以该状态终止；正常收敛、达上限安全停止或无进展熔断时 `status` 为 `completed`，是否清零由外层 `has_unresolved` 表达；`changed` 对比整块 `loop` 起点与终点；`has_findings` 任一轮为 `true` 即 `true`。

## 诚实收尾

最终报告须列出全部步骤的状态、上下文模式、人工确认结论、循环实际执行轮数（`iterations_run`）、各步 `outputs` 与 `done_criteria` 核验结果、实际命令与版本证据，以及任何 `has_unresolved` 残留项或未验证边界；存在未满足判据或遗留问题时不得宣称“全量通过”。
