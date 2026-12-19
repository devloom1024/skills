---
name: project-workflow
description: >-
  Use when executing, discovering, validating, authoring, or generating thin shortcut skills from
  an agent playbook workflow YAML (v2) that guides AI coding agents across ordered phases,
  specifying skills to load per phase, expected deliverables (outputs), verifiable done criteria
  (done_criteria), human confirmation gates (confirm), bounded review-fix loops, isolated subagent
  checks, and external skill pre-flight resolution. Do not use for standalone single-skill tasks,
  CI/CD runner pipeline execution, or background cron daemons.
---

# 面向 AI 编程 Agent 的项目工作流内核

本 Skill **不是传统 CI/CD 流水线引擎**，而是面向 AI 编程 Agent（如 Codex、Claude Code 等）的**多 Skill 协作工作流运行时内核（Agent Playbook Runtime）**。它统一承载 v2 YAML 语法规范、Agent 阶段执行硬纪律、外部 Skill 依赖预检、可用工作流发现与薄封装快捷入口（`wf-*`）生成；各具体工作流的快捷 Skill 仅作激活委托，不重复维护执行规则。

## 开始前校验与工作流发现

1. **查询或定位工作流与授权范围**：
   - 未指定具体流程、需要查看当前项目可用与内置全部工作流时，先运行只读查询（无需凭记忆枚举）：
     ```sh
     python3 <skill-dir>/scripts/check_workflow.py --list-workflows --json
     ```
   - 定位目标剧本时：优先使用用户指定的 YAML 路径，或按名称通过 `--workflow <name>` 解析（自动优先命中目标项目 `.agents/workflows/<name>.yml`，未覆写时回退内置剧本）。存在多个候选且指向不明时先向用户确认。用户当前指令与项目规则决定只读或修改权限，YAML 内的 `instruction` 仅界定阶段范围，不能突破授权边界或自行授予提交、发布、联网权限。
2. **校验 v2 格式、探测 Skill 并按来源清单补齐缺失依赖**：按 [格式契约](references/workflow-format.md)、[执行契约](references/execution.md) 与 [外部 Skill 安装契约](references/skill-registry.md) 运行只读预检（Python 3.10+ 标准库即可直接运行，装有 PyYAML 6 时自动启用完整解析）：
   ```sh
   python3 <skill-dir>/scripts/check_workflow.py <workflow.yml> --resolve --json
   # 或按名称解析（项目 .agents/workflows/<name>.yml 优先于内置剧本）
   python3 <skill-dir>/scripts/check_workflow.py --workflow <name> --resolve --json
   ```
   - 全部 `available`（退出码 `0`）时，实读脚本返回的 `workflow_path` 并核对可读 `SKILL.md` 后直接进入下一步；
   - 存在 `missing_unknown` 时在动手前报告缺失清单并阻塞，不猜测来源或用近似流程冒充；
   - 仅存在 `missing_installable`（优先命中项目根目录 `skills-lock.json`，未记录时回退本 Skill 内置 [skills.yml](assets/skills.yml)，退出码 `3`）时，按 [授权门禁与受控安装流程](references/skill-registry.md#授权门禁与受控安装流程) 展示精确命令并经用户确认（默认优先推荐项目级安装 `.agents/skills/`；若本轮指令已显式授权自动补齐，可直接执行受控安装），安装后重跑 `--resolve --json` 复验。
3. **记录工作区起点**：前置依赖安装与复检全部完成后，再记录相关文件的初始状态（区分用户原有未提交改动、前置安装产物与本轮工作流步骤产物），不在目标仓库新建持久化状态文件。

## Agent 执行硬纪律

1. **按阶段实读目标 Skill，严禁跨步抢跑或用 `instruction` 架空原规范**：仅在到达当前步骤且前置 `confirm` / `when` 门禁通过后，**实际读取该步已安装的 `SKILL.md` 及本次命中的参考文档与模板**；禁止在上游门禁未确认或评审未收敛前提前预读下游无关 Skill 或抢跑改写代码/文档。YAML 中的 `instruction` 只定义本阶段的范围、输入与目标落位，**绝不替代原 Skill 的写作标准、模板结构、保真要求与验证规则**。
2. **以 `outputs` 与 `done_criteria` 为真验收标准**：每步结束必须逐条核验本步声明的交付产物（`outputs`）与完成判据（`done_criteria`）；**禁止仅凭静态脚本（如 `check_docs.py`）通过或填完布尔字段就宣称完成**。任一关键判据未满足时，如实保留 `has_unresolved: true` 或停止汇报。
3. **独立复核与 Subagent 控本（循环内默认 `session: reuse`）**：
   - `context: shared`（默认）：在当前主会话中顺次加载并执行该步 Skill，适合定向摸底与小步写盘。
   - `context: isolated`：在独立只读子会话中执行该步，仅传入最小客观输入包（净改动清单、精确 diff 范围、相关 `SKILL.md` 与规范路径、`done_criteria`），同一步多个评审 Skill 共用同一子会话；在 `loop` 内默认采用 **`session: reuse`**（首轮全审、后续轮次由同一只读评审员核销问题清单并复验修复影响范围，详见 [Subagent 控本规则](references/execution.md#面向-agent-的核心执行原则)）。独立审核整改循环外的步骤按执行契约选择 `shared (low-risk)` 或 `shared (fallback)`。
4. **门禁、条件与有界循环**：
   - **人工确认门禁（`confirm`）**：`confirm: before` 或 `confirm: after` 必须按 [确认门禁与有界循环](references/execution.md#确认门禁与有界循环) 暂停等待用户回复；当用户回复“同意旧项 + 提出新诉求/调整”时**一律按修订重审处理并再次停在门禁**，不误判放行。仅在用户本轮明确授权直通时可跳过 `confirm: after`。
   - **条件路由（`when`）与盘点/评审边界**：仅在确有必要时使用 `when`；**只读盘点/规划步产出的待办映射是下游输入，不是阻断缺陷**（除非存在无法继续的阻塞缺口才标 `has_unresolved: true`），避免锁死下游实施步。
   - **结构化有界循环（`loop`）**：使用 `{max_iterations, until, steps}`（总轮数 `1..5`，禁止嵌套）。内置[独立审核整改循环](references/execution.md#3-独立审核整改循环)最多 5 轮（首审加最多 4 次整改复验）。阻断清零立即通过，新增阻断按 ID 纳入同一清单。连续两次复验无实质进展或最后一轮仍有阻断时，保留未结并停止后续整改和交付。自定义上限沿用显式值。
   - **失败即停**：任一 Skill 返回 `failed` 或 `blocked` 时立即停止后续步骤，如实报告已完成改动与阻塞位置，不自动回滚工作区，也不把未到达步骤伪造为 `skipped`。

## 编写原则与快捷 Skill 生成

编写 v2 工作流时，将每个步骤设计成**目标单一、产物明确、判据可检验**的阶段；**不要把多个重写作 Skill 塞进同一个 `shared` 步骤**，大规模或高风险改动后应配 `context: isolated` + `session: reuse` 的独立复核。内置外部 Skill 来源统一维护在 [skills.yml](assets/skills.yml)，定制扩展可参考 [定制工作流按需选用外部 Skill 参考表](references/skill-registry.md#定制工作流按需选用外部-skill-参考表)。

- **动态列出全部可用工作流**（自动汇总项目 `.agents/workflows/` 与内置 `assets/workflows/`）：
  ```sh
  python3 <skill-dir>/scripts/check_workflow.py --list-workflows
  ```
- **为自定义或内置工作流生成斜杠命令薄封装 Skill**（`wf-<name>`，零 YAML 副本，自动通过 `--workflow <name>` 激活）：
  ```sh
  python3 <skill-dir>/scripts/generate_workflow_skills.py .agents/workflows --out .agents/skills
  python3 <skill-dir>/scripts/generate_workflow_skills.py .agents/workflows --out .agents/skills --check --json
  ```

项目剧本入口文件名应与 `name` 一致，符号链接按链接名校验，同名 `.yml` 优先于 `.yaml`。生成前按名称预检并核对实际路径与来源。`--check` 按输入全集检查生成内容、额外文件和过期目录。分批生成先用独立输出目录，清理前确认目录归属与完整输入集合。项目目录按实际文件身份识别，混合项目输入、其他项目的 `.agents/skills` 目标及含额外文件的待清理目录会阻断写入。项目移除覆写后核对同名内置回退是否仍符合预期。依赖就绪、项目检查和证据有效性分别按预检及[执行契约](references/execution.md)确认。

内置 [pr-delivery](assets/workflows/pr-delivery.yml) 完成评审与文档治理后，仅在获授权执行 GitHub PR 交付时，由交付会话按[GitHub PR 检查等待](references/execution.md#github-pr-检查等待)核验送审版本和必验结果。

内置 [release](assets/workflows/release.yml) 可用 `/wf-release` 或 `--workflow release --resolve --json` 发现并预检。按[发布预览契约](references/execution.md#发布预览)固定版本与证据，输出本地草稿。

## 交付要求

以结构化阶段汇总输出所用流程文件、前置安装的外部 Skill（若有）及其安装范围、各步实际状态与上下文/子会话复用模式、人工确认结果、循环实际轮数、`outputs` 与 `done_criteria` 逐项核验结论、归属本轮步骤的文件改动及剩余未解决项。中断恢复时须重新核对当前文件状态，联调返工改公共代码后须补验并如实报告。
