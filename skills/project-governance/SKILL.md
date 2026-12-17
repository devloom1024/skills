---
name: project-governance
description: >-
  Use when initializing or checking repository collaboration rules, contributor guides, pull request
  templates and GitHub Issue Forms. Do not use for implementing features or operating a remote repository.
---

# 仓库协作治理

先读项目规则、现有模板和检查入口，核对实际协作方式。以项目根目录为参数，从本 Skill 目录运行。Python 3.10+ 标准库即可。

```sh
python3 scripts/governance.py check /path/to/project
python3 scripts/governance.py init /path/to/project
```

`check` 只读。获准初始化后执行 `init`，预检所有目标后仅创建缺失文件，重跑沿用已有正文。按项目实际情况补充验证命令、分支策略与审批人。向用户报告保留、创建、冲突和检查结果。遇到多个候选先指定映射。

[PR](assets/templates/pr.md) · [Bug](assets/templates/bug.yml) · [Feature](assets/templates/feature.yml) · [Task](assets/templates/task.yml) · [贡献指南](assets/templates/contributing.md) · [协作规范](assets/templates/collaboration.md)

## 可选配置

把以下 JSON 放在目标项目内，例如 `governance.json`，在两条命令后加 `--config governance.json`。`paths` 可逐项指定 `pr`、`bug`、`feature`、`task`、`contributing`、`collaboration`。已有模板按结构核验，`required` 为项目额外要求出现的文字。`fields` 只为新建的 Issue Form 追加可选输入字段，已存在的表单由维护者按需合并。

```json
{
  "paths": {"bug": ".github/ISSUE_TEMPLATE/defect.yml", "pr": "docs/PULL_REQUEST_TEMPLATE.md"},
  "required": {"pr": ["验证"]},
  "fields": {"bug": {"platform": "系统与版本"}}
}
```

按 [GitHub Issue Forms 语法](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-issue-forms) 核对发布前预览。脚本验证支持的 YAML 子集、表单基本结构、字段 ID 和项目要求，复杂 YAML 由现有工具补验。额外表单、标签、CODEOWNERS 和安全披露政策依项目授权选用。保留项目原有 CI 与维护权限。
