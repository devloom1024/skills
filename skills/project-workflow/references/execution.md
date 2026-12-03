# 执行、证据和阶段结果

与 [Workflow YAML 格式契约](workflow-format.md) 配合使用。Agent 在当前任务会话内维护步骤状态，不在目标仓库生成临时状态库。每次调用具体 Skill 前，必须读取该 Skill 实际安装的 `SKILL.md` 及本次任务命中的按需参考，不凭记忆近似执行。

## 起点记录与上下文交接

1. **前置依赖就绪后再隔离初始现场**：若预检阶段按 [外部 Skill 安装契约](skill-registry.md) 经授权补齐了外部 Skill，须在安装与二次 `--resolve` 复检完成后，再记录用户授权范围、YAML 内容与涉及文件的初始快照/摘要（区分用户既有未提交修改、前置安装产物、其他进程改动与本工作流各步产生的新改动），确保项目级安装落盘的 `.agents/skills/` 或 `skills-lock.json` 不污染后续步骤的 `changed` 判定。不使用 `git reset` / `stash` 改动用户工作区；本地 Git 查询统一使用只读无锁参数（`git --no-optional-locks -c diff.autoRefreshIndex=false` 及 `--no-ext-diff --no-textconv`）。
2. **`context: shared` 与 `context: isolated` 调度**：
   - **`shared`（默认）**：在当前主会话中依次应用各 Skill，向下一项传递统一的任务目标、授权边界、已发生的文件变更、保留义务、已发现问题与未验证范围。
   - **`isolated`（独立子会话）**：当步骤声明 `context: isolated` 且宿主支持子 Agent 工具时，为该步启动干净的子 Agent 会话。主 Agent 仅向子 Agent 传入**客观输入包**（目标仓库路径、该步已解析的 `SKILL.md` 路径、基准版本/本轮改动文件清单、用户授权边界与该步 `instruction`），**不灌入前序修改者的主观辩解或无关长篇参考**，从而消除“刚写完代码紧接着审自己”的确认偏误与上下文污染。子 Agent 完成后返回结构化证据与四项阶段结果，主 Agent 核对工作区状态后汇入流程账本。若当前宿主不支持子 Agent，自动回退为 `shared` 执行并在交付报告中标明 `shared (fallback)`。

## 阶段结果

每个 step 执行完毕后，统一结算以下四项结果用于后续 `when` 判断与最终报告（此为运行时汇总结构，非 YAML 配置字段）：

```yaml
step: simplify
context_mode: shared
status: completed
changed: true
has_findings: false
has_unresolved: false
```

| 结果字段 | 取值与判定规则 |
|---|---|
| `status` | `completed`：本步要求的调查、评审或修改任务已正常走完并得出结论（允许带有评审发现）；`skipped`：`when` 判定为 `false` 未调用 Skill；`blocked`：缺少必要前置条件、授权或 `when` 求值为 `unknown`；`failed`：执行异常或核心任务未能完成 |
| `changed` | 本步结束时相对**本步起点**，授权范围内是否存在归属本步的净文件变更（`true` / `false`，无法确认归属时为 `null`） |
| `has_findings` | 本步至少一个 Skill 识别出需处理的实质问题（已证实缺陷、正式规范违反或明确缺失的交付要求）时为 `true`；普通风格偏好或可选简化候选不计入；检查范围内确认无问题为 `false`，证据不足为 `null` |
| `has_unresolved` | 本步结束交接时，本步新发现或继承自前序步骤的实质问题是否仍未解决：全部已修复或有确凿排除证据时为 `false`，仍有遗留为 `true`，无法证实为 `null` |

- **多 Skill 合并规则**：同一 step 内任一 Skill `failed` / `blocked` 则整步立即以该状态终止；`changed` 对比整步起点与终点；`has_findings` 任一为 `true` 即 `true`（无 `true` 但含 `null` 则 `null`）；`has_unresolved` 逐项核销，只有后序 Skill 给出真实修复或复核通过证据才能消除前序遗留问题，不能简单用最后一个 Skill 的局部结论覆盖。
- **跳过与未到达步骤**：因 `when=false` 跳过的步骤记为 `status=skipped, changed=false, has_findings=null, has_unresolved=null`（注意：下游引用跳过步骤的条件可搭配 `{step: X, field: status, equals: completed}` 或 `{step: X, field: changed, equals: true}` 避免触发 `unknown` 阻塞）。因前序失败/阻塞而未到达的步骤仅标为“未执行”。

## 确认门禁与有界循环

### 1. 人工确认门禁（`confirm`）

- **`confirm: before`**：在 `when` 求值为 `true` 后、执行该步前暂停，向用户展示即将执行的范围、`confirm_prompt`（若有）及预期影响；用户同意后继续，用户拒绝则将该步记为 `blocked` 并终止流程。
- **`confirm: after`**：在本步产出阶段性成果（如根因排查报告、目标设计文档、事故复盘）后暂停，向用户呈现关键结论、产物路径与待拍板点（结合 `confirm_prompt`），等待三种明确回复之一：
  1. **确认继续**：正常结算本步四项结果并进入后续步骤；
  2. **提出修改意见**：原地按反馈修订本步产物并重新核验，再交由用户确认（不提前进入下一步）；
  3. **终止流程**：保留当前工作区产物与报告，流程在此安全结束（未到达步骤记为“未执行”）。
- **免确认授权边界**：仅当用户本轮触发指令明确要求“跳过中间确认一路执行”且总授权覆盖后续写盘范围时，方可直通 `confirm: after`；未获明确授权时严禁跳过门禁。

### 2. 结构化有界循环（`loop`）

对于包含 `loop: {max_iterations, until, steps}` 的步骤，按以下严格规则执行（`i = 1 .. max_iterations`）：

1. **逐轮执行与提前收敛点**：在每轮内按序执行 `loop.steps`；一旦到达 **`until` 所引用的最晚子步完成时**，立即按三值逻辑求值 `until`：
   - **`true`**：循环成功收敛，立即退出当前轮及整个循环（不再执行该检查点之后的修复子步）。
   - **`unknown`**：立即将本循环步记为 `blocked` 并终止整个工作流。
   - **`false` 且 `i == max_iterations`（最后一轮）**：**不再执行该检查点之后会修改代码的子步**，避免留下未经下一轮独立复核的裸改动；循环安全终止，由外层结果如实反映剩余 `has_unresolved`。
   - **`false` 且 `i < max_iterations`**：继续执行本轮剩余子步（例如 `remediate`），随后进入第 `i + 1` 轮。
2. **无进展熔断（No-Progress Guard）**：若当前轮 `until` 为 `false`，且本轮后续修复子步执行完毕后**既未产生任何净文件改动（`changed: false`）也未消减未决问题**，立即提前终止循环并保留 `has_unresolved: true`，不空转消耗剩余轮次。
3. **循环步外层汇总**：循环结束时对外同样结算四项结果用于下游 `when`：
   - `status`：任一子步 `failed` / `blocked` 或 `until` 求值 `unknown` 时立即以该状态终止；正常收敛、达上限安全停止或无进展熔断时均为 `completed`（是否清零由 `has_unresolved` 表达）。
   - `changed`：对比整块 `loop` 起点与终点，任一轮产生归属本轮净改动则为 `true`（否则 `false` / `null`）。
   - `has_findings`：任一轮检出实质问题即为 `true`（各轮均无为 `false`，证据不足为 `null`）。
   - `has_unresolved`：取最后一轮结束时（收敛点或终止点）的剩余未决状态（`until` 满足清零为 `false`，达上限/无进展残留为 `true`，无法证实为 `null`）。

## 有界修复闭环与收尾规则

1. **前置全量预检与依赖就绪**：在运行第一步前完成 YAML 结构校验、全部分支（含循环子步）的 Skill 本地探测及经授权的外部 Skill 安装复检（见 [外部 Skill 安装契约](skill-registry.md)），避免执行过半才因缺少后续 Skill 中断。
2. **优先使用 `loop` 编排“独立评审 ↔ 有界修复”闭环**：只读评审本身不授予修改权限；若用户已授权实施维护，推荐使用 `loop`（`max_iterations: 2..3`，外层以 `review_and_fix.has_unresolved == false` 放行下游文档同步，见 [代码简化闭环](../assets/workflows/code-cleanup.yml)、[Bug 排查与修复](../assets/workflows/bug-fix-pstack.yml) 与 [新功能完整开发](../assets/workflows/feature-dev-pstack.yml)），保证每次修复改动都经过独立子会话复核，绝不隐式死循环。
3. **诚实收尾**：最终报告须列出全部步骤的状态、人工确认结论、循环实际执行轮数（`iterations_run`）与每轮摘要、上下文模式、实际命令与版本证据及任何 `has_unresolved` 残留项；即使所有步骤走完，存在未验证缺口或遗留问题时也不得宣称“全量质量通过”。
