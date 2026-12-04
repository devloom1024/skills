---
name: wf-feature-dev-pstack
description: >-
  Use when running the end-to-end feature-dev-pstack workflow for full feature delivery
  covering exploration, design and architecture confirmation, TDD implementation, isolated
  blast-radius and code review loop, and doc closure. Do not use for small bug fixes or
  standalone single-skill tasks.
---

<!-- Generated from workflow "feature-dev-pstack" by project-workflow/scripts/generate_workflow_skills.py. Do not edit directly. -->

# 工作流快捷入口：新功能完整开发工作流（pstack）（`feature-dev-pstack`）

联动 pstack 与 Agent Notes 的新功能完整开发剧本：现状与范本摸底、架构形态定形与方案确认、TDD 驱动实现、复用单评审子会话的独立爆炸半径与代码评审闭环，以及模式 A 文档与决策收尾（需额外安装 how、architect、tdd、blast-radius 与 write-notes-like-deepseek）。

本 Skill 仅作为 `feature-dev-pstack` 工作流的薄封装激活入口，不重复维护执行规则或 YAML 副本。

## 激活与执行

1. **加载运行时内核**：先读取已安装的 `project-workflow` Skill，严格遵循其执行契约、门禁、子会话控本与交付要求；若当前环境未安装 `project-workflow`，先提示用户通过 `npx skills add devloom1024/skills --skill project-workflow` 安装并暂停。
2. **定位剧本并预检依赖**：运行 `project-workflow` 只读预检脚本（自动优先命中目标项目 `.agents/workflows/feature-dev-pstack.yml`，未覆写时回退内置剧本）：
   ```sh
   python3 <project-workflow-dir>/scripts/check_workflow.py --workflow feature-dev-pstack --resolve --json
   ```
3. **实读真实 YAML 并按内核推进**：读取脚本返回的 `workflow_path`，按 `project-workflow` 契约完成缺失依赖补齐（若有）与全部阶段执行。
