---
name: project-workflow
description: >-
  Use when executing or authoring an agent-driven project workflow YAML file with ordered steps,
  conditional routing, optional isolated subagent contexts, multiple skills per step, or pre-run
  external skill resolution and installation backed by skills-lock.json and the built-in skill
  catalog. Do not use for standalone single-skill tasks, CI/CD runner pipeline execution, or
  background cron daemons.
---

# Agent 驱动的项目工作流

读取项目指定的 YAML 工作流定义，由当前 Agent 按顺序调度各专项 Skill、隔离或传递阶段上下文、核对证据并按三值条件决定后续路径。YAML 仅声明任务编排，不替代各专项 Skill 的分析与验证规则。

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

## 执行与上下文控制

- **顺序与三值条件**：按 `steps` 顺序逐一评估。省略 `when` 时直接执行；条件支持单条件、`all`、`any`、`not`（三值逻辑：`true` 执行、`false` 跳过、`unknown` 标记为 `blocked` 并停止）。
- **上下文隔离模式（`context`）**：
  - `shared`（默认）：在当前会话内顺序加载并应用该步各 Skill，直接共享任务背景与前置产物。
  - `isolated`：当宿主支持派生子 Agent（Subagent）时，在干净的独立子会话中执行该步，仅传入明确的任务目标、授权边界、已解析的 `SKILL.md` 路径、基准/改动范围与必要的上步结论摘要——**推荐用于修改后的 `code-review` 或独立复核步骤，避免上下文膨胀与自审确认偏误**。宿主不支持子 Agent 时优雅降级为 `shared`，并在报告中注明实际运行模式。
- **阶段结果汇总**：每步结束时按 [阶段结果契约](references/execution.md#阶段结果) 结算 `status`、`changed`、`has_findings`、`has_unresolved`。同一 step 内串联多个 Skill 时，后项接收前项产物但不能掩盖前项的失败或未决问题。
- **失败即停与现场保护**：任一 Skill 返回 `failed` 或 `blocked` 时，立即停止当前 step 剩余项及后续步骤，如实报告已完成改动与阻塞位置，不自动回滚用户工作区，也不将未到达的步骤伪造为 `skipped`。

## 编写与有界闭环模式

编写工作流时按实际需求选择或裁剪示例，内置外部 Skill 来源统一维护在 [skills.yml](assets/skills.yml)（目标项目级依赖由 `skills-lock.json` 原生跟踪，无需额外自建登记文件），不强塞无关治理环节：
- **纯本仓工作流（零外部依赖）**：[代码简化闭环](assets/workflows/code-cleanup.yml) · [PR 交付收尾](assets/workflows/pr-delivery.yml) · [事故复盘沉淀规范](assets/workflows/incident-to-standards.yml)
- **联动 `pstack` 完整研发流（支持预检并按授权补齐）**：[Bug 排查与修复](assets/workflows/bug-fix-pstack.yml) · [新功能完整开发](assets/workflows/feature-dev-pstack.yml)
- **单向有界修复闭环**：首版不支持无限循环、并行、变量插值或任意 Shell 字段；需要“修改 → 评审 → 修复 → 复核”闭环时，使用显式的有界步骤配合 `when` 条件（如 `simplify -> review (isolated) -> remediate -> recheck (isolated)`）。
- **细粒度条件拆分**：`when` 引用已结算的前序 step 汇总字段；若两个 Skill 之间需要条件分流，拆分为两个独立 step。

## 交付要求

汇总输出所用流程文件、前置安装的外部 Skill（若有）及其安装范围、各步实际状态与上下文模式（执行 / 条件跳过 / 阻塞 / 未到达）、调用的 Skill 顺序、四项结果字段与核心证据、归属本轮步骤的文件改动及剩余未解决项。中断恢复时须重新核对当前文件状态与快照有效性，不盲信历史 `completed` 结论。
