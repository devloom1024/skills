---
name: wf-pr-delivery
description: >-
  Use when running the end-to-end pr-delivery workflow for pre-merge isolated code review,
  reference doc synchronization, documentation governance checks, and optional tracking of
  GitHub checks during authorized PR delivery. Do not use for standalone single-skill code
  review or direct doc edits outside PR delivery.
---

<!-- Generated from workflow "pr-delivery" by project-workflow/scripts/generate_workflow_skills.py. Do not edit directly. -->

# 工作流快捷入口：PR 交付收尾工作流（`pr-delivery`）

独立代码评审通过后按需同步现状文档并完成治理体检。仅在获授权执行 GitHub PR 交付时，由交付会话按 project-workflow 执行契约中的「GitHub PR 检查等待」核验必验检查并汇总结果。

本 Skill 仅作为 `pr-delivery` 工作流的薄封装激活入口，不重复维护执行规则或 YAML 副本。

## 激活与执行

1. **加载运行时内核**：先读取已安装的 `project-workflow` Skill，严格遵循其执行契约、门禁、子会话控本与交付要求；若当前环境未安装 `project-workflow`，先提示用户通过 `npx skills add devloom1024/skills --skill project-workflow` 安装并暂停。
2. **定位剧本并预检依赖**：运行 `project-workflow` 只读预检脚本（自动优先命中目标项目 `.agents/workflows/pr-delivery.yml`，未覆写时回退内置剧本）：
   ```sh
   python3 <project-workflow-dir>/scripts/check_workflow.py --workflow pr-delivery --resolve --json
   ```
3. **实读真实 YAML 并按内核推进**：读取脚本返回的 `workflow_path`，按 `project-workflow` 契约完成缺失依赖补齐（若有）与全部阶段执行。
