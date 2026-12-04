---
name: wf-optimize-pstack
description: >-
  Use when running the end-to-end optimize-pstack workflow for targeted enhancement or
  refactoring of existing modules with lightweight planning, confirmation, TDD implementation,
  isolated review loop, and doc sync. Do not use for large cross-module greenfield features or
  standalone code review.
---

<!-- Generated from workflow "optimize-pstack" by project-workflow/scripts/generate_workflow_skills.py. Do not edit directly. -->

# 工作流快捷入口：存量优化与增量改进工作流（pstack）（`optimize-pstack`）

联动 pstack 与 Agent Notes 的存量优化与增量改进剧本：轻量定向摸底与范本对齐、会话内执行方案确认、TDD 驱动改造与局部清理、控本复用单评审子会话闭环，以及按需轻量文档与决策同步（需额外安装 how、architect、tdd、blast-radius 与 write-notes-like-deepseek）。

本 Skill 仅作为 `optimize-pstack` 工作流的薄封装激活入口，不重复维护执行规则或 YAML 副本。

## 激活与执行

1. **加载运行时内核**：先读取已安装的 `project-workflow` Skill，严格遵循其执行契约、门禁、子会话控本与交付要求；若当前环境未安装 `project-workflow`，先提示用户通过 `npx skills add devloom1024/skills --skill project-workflow` 安装并暂停。
2. **定位剧本并预检依赖**：运行 `project-workflow` 只读预检脚本（自动优先命中目标项目 `.agents/workflows/optimize-pstack.yml`，未覆写时回退内置剧本）：
   ```sh
   python3 <project-workflow-dir>/scripts/check_workflow.py --workflow optimize-pstack --resolve --json
   ```
3. **实读真实 YAML 并按内核推进**：读取脚本返回的 `workflow_path`，按 `project-workflow` 契约完成缺失依赖补齐（若有）与全部阶段执行。
