---
name: wf-docs-init
description: >-
  Use when running the end-to-end docs-init workflow to bootstrap project documentation
  governance, initial system reference, contributor guides, and check_docs verification. Do
  not use for migrating an existing legacy docs tree or editing a single doc file.
---

<!-- Generated from workflow "docs-init" by project-workflow/scripts/generate_workflow_skills.py. Do not edit directly. -->

# 工作流快捷入口：项目文档初始化工作流（`docs-init`）

纯本仓项目文档初始化剧本：先建立最小 AGENTS.md、导航骨架、决策记录协议与 check_docs.py 检查入口，经人工确认后按真实源码与工具链补写初始系统现状与开发测试指南，最后验收导航与体检（零外部依赖）。

本 Skill 仅作为 `docs-init` 工作流的薄封装激活入口，不重复维护执行规则或 YAML 副本。

## 激活与执行

1. **加载运行时内核**：先读取已安装的 `project-workflow` Skill，严格遵循其执行契约、门禁、子会话控本与交付要求；若当前环境未安装 `project-workflow`，先提示用户通过 `npx skills add devloom1024/skills --skill project-workflow` 安装并暂停。
2. **定位剧本并预检依赖**：运行 `project-workflow` 只读预检脚本（自动优先命中目标项目 `.agents/workflows/docs-init.yml`，未覆写时回退内置剧本）：
   ```sh
   python3 <project-workflow-dir>/scripts/check_workflow.py --workflow docs-init --resolve --json
   ```
3. **实读真实 YAML 并按内核推进**：读取脚本返回的 `workflow_path`，按 `project-workflow` 契约完成缺失依赖补齐（若有）与全部阶段执行。
