---
name: wf-docs-migrate
description: >-
  Use when running the end-to-end docs-migrate workflow to inventory, confirm, faithfully
  migrate, independently verify, and reconcile a legacy documentation tree while preserving
  long-lived designs in place. Do not use for greenfield docs initialization or single-file
  doc edits.
---

<!-- Generated from workflow "docs-migrate" by project-workflow/scripts/generate_workflow_skills.py. Do not edit directly. -->

# 工作流快捷入口：旧文档迁移收敛工作流（`docs-migrate`）

纯本仓旧文档树高保真迁移收敛剧本：先全量盘点并建立信息保真基线，经人工确认后分步重建治理骨架、重构存量工程规范、高保真迁入架构/子系统/设计/操作指南（长期设计默认原位维护，未分类或冲突文档保留并标待核实），再通过独立视角保真复核循环补齐遗漏，最后更新全仓引用、按授权清理已清空职责的一次性临时/旧材料并完成 check_docs.py 终检对账（零外部依赖）。

本 Skill 仅作为 `docs-migrate` 工作流的薄封装激活入口，不重复维护执行规则或 YAML 副本。

## 激活与执行

1. **加载运行时内核**：先读取已安装的 `project-workflow` Skill，严格遵循其执行契约、门禁、子会话控本与交付要求；若当前环境未安装 `project-workflow`，先提示用户通过 `npx skills add devloom1024/skills --skill project-workflow` 安装并暂停。
2. **定位剧本并预检依赖**：运行 `project-workflow` 只读预检脚本（自动优先命中目标项目 `.agents/workflows/docs-migrate.yml`，未覆写时回退内置剧本）：
   ```sh
   python3 <project-workflow-dir>/scripts/check_workflow.py --workflow docs-migrate --resolve --json
   ```
3. **实读真实 YAML 并按内核推进**：读取脚本返回的 `workflow_path`，按 `project-workflow` 契约完成缺失依赖补齐（若有）与全部阶段执行。
