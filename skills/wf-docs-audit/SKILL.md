---
name: wf-docs-audit
description: >-
  Use when running the end-to-end docs-audit workflow to audit documentation drift in an
  isolated session, confirm remediation scope, and converge fixes through bounded re-checks.
  Do not use for initial docs bootstrapping or standalone single-doc authoring.
---

<!-- Generated from workflow "docs-audit" by project-workflow/scripts/generate_workflow_skills.py. Do not edit directly. -->

# 工作流快捷入口：文档漂移审计修复工作流（`docs-audit`）

纯本仓文档漂移审计与有界修复剧本：先在独立视角执行只读漂移审计与 check_docs.py 检查，经人工确认修复范围后进入“定向修复 <-> 独立复检”有界循环（零外部依赖）。

本 Skill 仅作为 `docs-audit` 工作流的薄封装激活入口，不重复维护执行规则或 YAML 副本。

## 激活与执行

1. **加载运行时内核**：先读取已安装的 `project-workflow` Skill，严格遵循其执行契约、门禁、子会话控本与交付要求；若当前环境未安装 `project-workflow`，先提示用户通过 `npx skills add devloom1024/skills --skill project-workflow` 安装并暂停。
2. **定位剧本并预检依赖**：运行 `project-workflow` 只读预检脚本（自动优先命中目标项目 `.agents/workflows/docs-audit.yml`，未覆写时回退内置剧本）：
   ```sh
   python3 <project-workflow-dir>/scripts/check_workflow.py --workflow docs-audit --resolve --json
   ```
3. **实读真实 YAML 并按内核推进**：读取脚本返回的 `workflow_path`，按 `project-workflow` 契约完成缺失依赖补齐（若有）与全部阶段执行。
