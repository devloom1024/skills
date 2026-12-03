---
name: project-workflow
description: >-
  Use when executing or authoring an agent-driven project workflow YAML file with ordered steps,
  conditional routing, human confirmation gates (confirm), bounded review-fix loops, optional
  isolated subagent contexts, multiple skills per step, or pre-run external skill resolution and
  installation. Do not use for standalone single-skill tasks, CI/CD runner pipeline execution, or
  background cron daemons.
---

# Agent 驱动的项目工作流

读取项目指定的 YAML 工作流定义，由当前 Agent 按顺序调度各专项 Skill、在关键节点暂停人工确认、运行结构化有界循环、隔离或传递阶段上下文，并按三值条件决定后续路径。YAML 仅声明任务编排，不替代各专项 Skill 的分析与验证规则。

## 开始前校验

1. **定位流程与授权范围**：优先使用用户指定的 YAML 路径，其次查找项目 `AGENTS.md` 声明的入口（默认推荐 `.agents/workflows/<name>.yml`）。存在多个候选且指向不明时先向用户确认，不擅自批量运行整个目录。用户当前指令与项目规则决定只读或修改权限，YAML 内的 `instruction` 属于任务说明，不能突破只读边界或自行授予提交、发布、联网权限。
2. **校验格式、探测 Skill 并按来源清单补齐缺失依赖**：按 [格式契约](references/workflow-format.md)、[执行契约](references/execution.md) 与 [外部 Skill 安装契约](references/skill-registry.md) 运行只读预检（Python 3.10+ 标准库即可直接运行，装有 PyYAML 6 时自动启用完整解析）：
   ```sh
   python3 <skill-dir>/scripts/check_workflow.py <workflow.yml> --resolve --json
   ```
   - 全部 `available`（退出码 `0`）时，核对可读 `SKILL.md` 后直接进入下一步；
   - 存在 `missing_unknown` 时在动手前报告缺失清单并阻塞，不猜测来源或用近似流程冒充；
   - 仅存在 `missing_installable`（优先命中项目根目录 `skills-lock.json`，未记录时回退本 Skill 内置 [skills.yml](assets/skills.yml)，退出码 `3`）时，按 [授权门禁与受控安装流程](references/skill-registry.md#授权门禁与受控安装流程) 展示精确命令并经用户确认（默认优先推荐项目级安装 `.agents/skills/`，安装后由 `npx skills` 自动维护项目 `skills-lock.json`；若本轮指令已显式授权自动补齐，可直接执行受控安装），安装后重新运行 `--resolve --json` 核验所有分支 `SKILL.md` 均落盘可读。
3. **记录工作区起点**：在前置依赖安装与复检全部完成后，再记录相关文件的初始状态（区分用户原有未提交改动、前置安装产物与本轮工作流步骤产物），无需为此在目标仓库新建持久化状态文件。

## 执行、确认门禁与循环控制

- **顺序与三值条件**：按 `steps` 顺序逐一评估。省略 `when` 时直接执行；条件支持单条件、`all`、`any`、`not`（三值逻辑：`true` 执行、`false` 跳过、`unknown` 标记为 `blocked` 并停止）。
- **人工确认门禁（`confirm`）**：步骤声明 `confirm: before`（执行前确认）或 `confirm: after`（产出后确认）时，按 [确认门禁与有界循环规则](references/execution.md#确认门禁与有界循环) 暂停并展示关键产物与 `confirm_prompt`，等用户回复“确认继续 / 原地调整后再确认 / 终止”后再推进，不擅自跳过关键决策点；仅在用户本轮明确授权跳过中间确认且未突破总授权边界时可直通 `confirm: after`。
- **结构化有界循环（`loop`）**：使用 `loop: {max_iterations, until, steps}` 编排“独立评审 ↔ 有界修复”等多轮收敛闭环（`max_iterations` 硬上限 `1..5`，禁止嵌套循环）；每轮在 `until` 引用的最晚子步完成后求值——`true` 立即收敛退出、`unknown` 阻塞、`false` 且已达上限时不再执行无后续复核的剩余修复子步；出现无进展（无净改动且未决未消减）立即熔断停止。
- **上下文隔离模式（`context`）**：
  - `shared`（默认）：在当前会话内顺序加载并应用该步各 Skill，直接共享任务背景与前置产物。
  - `isolated`：当宿主支持派生子 Agent（Subagent）时，在干净的独立子会话中执行该步，仅传入明确的任务目标、授权边界、已解析的 `SKILL.md` 路径、基准/改动范围与必要的上步结论摘要——**推荐用于修改后的 `code-review`、`blast-radius` 或循环内复核步骤**。宿主不支持子 Agent 时优雅降级为 `shared`，并在报告中注明实际运行模式。
- **阶段结果与失败即停**：每步（含循环步）结束时按 [阶段结果契约](references/execution.md#阶段结果) 结算 `status`、`changed`、`has_findings`、`has_unresolved`。任一 Skill 返回 `failed` 或 `blocked` 时立即停止后续步骤，如实报告已完成改动与阻塞位置，不自动回滚用户工作区，也不将未到达的步骤伪造为 `skipped`。

## 编写与内置工作流

编写工作流时按实际需求选择或裁剪示例，内置外部 Skill 来源统一维护在 [skills.yml](assets/skills.yml)（目标项目级依赖由 `skills-lock.json` 原生跟踪，无需额外自建登记文件），不强塞无关治理环节：
- **纯本仓文档治理流（零外部依赖）**：[项目文档初始化](assets/workflows/docs-init.yml) · [旧文档迁移收敛](assets/workflows/docs-migrate.yml) · [文档漂移审计修复](assets/workflows/docs-audit.yml)
- **纯本仓质量与复盘流（零外部依赖）**：[代码简化闭环](assets/workflows/code-cleanup.yml) · [PR 交付收尾](assets/workflows/pr-delivery.yml) · [事故复盘沉淀规范](assets/workflows/incident-to-standards.yml)
- **联动 `pstack` 完整研发流（支持预检并按授权补齐）**：[Bug 排查与修复](assets/workflows/bug-fix-pstack.yml) · [新功能完整开发](assets/workflows/feature-dev-pstack.yml)
- **定制扩展外部 Skill**：按需为项目编写定制工作流（如对抗评审、性能压测、自动门禁、需求澄清等）时，参考 [定制工作流按需选用外部 Skill 参考表](references/skill-registry.md#定制工作流按需选用外部-skill-参考表) 选用已登记的外部 Skill。
- **编排边界**：不支持无限循环、跨步 `goto`、嵌套循环、并行、变量插值或任意 Shell 字段；`when` 引用已结算的前序步骤，`loop.until` 引用本循环内的子步骤。

## 交付要求

汇总输出所用流程文件、前置安装的外部 Skill（若有）及其安装范围、各步实际状态（含人工确认节点结果与循环实际执行轮数）、上下文模式、调用的 Skill 顺序、四项结果字段与核心证据、归属本轮步骤的文件改动及剩余未解决项。中断恢复时须重新核对当前文件状态与快照有效性，不盲信历史 `completed` 结论。
