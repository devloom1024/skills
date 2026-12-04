---
name: wf-bug-fix-pstack
description: >-
  Use when running the end-to-end bug-fix-pstack workflow combining root-cause investigation,
  confirmation, TDD bug reproduction and fix, isolated blast-radius and code review loop, and
  reference doc sync. Do not use for greenfield feature development or standalone read-only
  code review.
---

<!-- Generated from workflow "bug-fix-pstack" by project-workflow/scripts/generate_workflow_skills.py. Do not edit directly. -->

# 工作流快捷入口：Bug 排查与修复工作流（pstack）（`bug-fix-pstack`）

联动 pstack 的 Bug 排查与修复完整剧本：只读代码走查与历史考古、根因人工确认、TDD 复现修复、独立视角爆炸半径与代码评审有界修复循环，以及现状文档同步（需额外安装 pstack 的 how、why、tdd、blast-radius）。

本 Skill 仅作为 `bug-fix-pstack` 工作流的薄封装激活入口，不重复维护执行规则或 YAML 副本。

## 激活与执行

1. **加载运行时内核**：先读取已安装的 `project-workflow` Skill，严格遵循其执行契约、门禁、子会话控本与交付要求；若当前环境未安装 `project-workflow`，先提示用户通过 `npx skills add devloom1024/skills --skill project-workflow` 安装并暂停。
2. **定位剧本并预检依赖**：运行 `project-workflow` 只读预检脚本（自动优先命中目标项目 `.agents/workflows/bug-fix-pstack.yml`，未覆写时回退内置剧本）：
   ```sh
   python3 <project-workflow-dir>/scripts/check_workflow.py --workflow bug-fix-pstack --resolve --json
   ```
3. **实读真实 YAML 并按内核推进**：读取脚本返回的 `workflow_path`，按 `project-workflow` 契约完成缺失依赖补齐（若有）与全部阶段执行。
