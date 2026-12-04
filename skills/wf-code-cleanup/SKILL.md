---
name: wf-code-cleanup
description: >-
  Use when running the end-to-end code-cleanup workflow combining contract-preserving code
  simplification with an isolated review and bounded fix loop. Do not use for standalone
  read-only code review or feature development.
---

<!-- Generated from workflow "code-cleanup" by project-workflow/scripts/generate_workflow_skills.py. Do not edit directly. -->

# 工作流快捷入口：代码简化闭环工作流（`code-cleanup`）

纯本仓代码质量剧本：先执行保义务代码简化，再进入有界“独立评审 <-> 有界修正”循环直至缺陷清零或达上限（零外部依赖）。

本 Skill 仅作为 `code-cleanup` 工作流的薄封装激活入口，不重复维护执行规则或 YAML 副本。

## 激活与执行

1. **加载运行时内核**：先读取已安装的 `project-workflow` Skill，严格遵循其执行契约、门禁、子会话控本与交付要求；若当前环境未安装 `project-workflow`，先提示用户通过 `npx skills add devloom1024/skills --skill project-workflow` 安装并暂停。
2. **定位剧本并预检依赖**：运行 `project-workflow` 只读预检脚本（自动优先命中目标项目 `.agents/workflows/code-cleanup.yml`，未覆写时回退内置剧本）：
   ```sh
   python3 <project-workflow-dir>/scripts/check_workflow.py --workflow code-cleanup --resolve --json
   ```
3. **实读真实 YAML 并按内核推进**：读取脚本返回的 `workflow_path`，按 `project-workflow` 契约完成缺失依赖补齐（若有）与全部阶段执行。
