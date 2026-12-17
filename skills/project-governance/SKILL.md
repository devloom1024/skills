---
name: project-governance
description: >-
  Use when initializing or checking repository collaboration rules, contributor guides, pull request
  templates, GitHub Issue Forms, SemVer sources, changelogs or release notes previews. Do not use for implementing features or operating a remote repository.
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

把以下 JSON 放在目标项目内，例如 `governance.json`，在两条命令后加 `--config governance.json`。`paths` 可逐项指定 `pr`、`bug`、`feature`、`task`、`contributing`、`collaboration`。已有表单按文件名和展示名匹配，重名或候选冲突须先消歧。`config.yml` 和 `config.yaml` 保留给 Issue 选择器。校验同一表单内无 ID 字段的标签与各选择字段的选项唯一性。`required` 为项目额外要求出现的文字。`fields` 只为新建的 Issue Form 追加可选输入字段，已存在的表单由维护者按需合并。

```json
{
  "paths": {"bug": ".github/ISSUE_TEMPLATE/defect.yml", "pr": "docs/PULL_REQUEST_TEMPLATE.md"},
  "required": {"pr": ["验证"]},
  "fields": {"bug": {"platform": "系统与版本"}}
}
```

按 [GitHub Issue Forms 语法](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-issue-forms) 核对发布前预览。脚本验证支持的 YAML 子集、表单基本结构、字段 ID 和项目要求，复杂 YAML 由现有工具补验。额外表单、标签、CODEOWNERS 和安全披露政策依项目授权选用。保留项目原有 CI 与维护权限。

## 版本与变更记录

项目规则指定唯一 `--source`，支持根 `VERSION` 等纯文本、`package.json` 顶层 `version`、`Cargo.toml` 的 `[package]` 或 `--cargo-table workspace.package`。Python 3.10 的 TOML 回退支持单行字面版本。其他清单由项目工具核对派生值。首次接入按授权运行 `init`，沿用已有文件。

```sh
python3 scripts/changelog.py init /path/to/project --source VERSION
python3 scripts/changelog.py check /path/to/project --source VERSION --impact visible --entry '支持离线导出'
python3 scripts/changelog.py check /path/to/project --source VERSION --impact internal --reason '仅整理测试夹具'
python3 scripts/changelog.py preview /path/to/project --source VERSION --phase release
```

按 [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) 和[模板](assets/templates/CHANGELOG.md)维护单一 `## [Unreleased]`，选用 Added、Changed、Deprecated、Removed、Fixed、Security。条目用单行列表逐项说明用户影响。发布时按 `## [1.2.0-rc.1] - 2026-01-15` 格式归档，日期与 SemVer 优先级降序，构建元数据不参与排序。默认 `development` 的版本源代表下一目标，须高于最近发布。`release` 要求最新条目精确匹配版本源、存在实际条目且待发布区已清空。

PR 核对实际差异和用户影响。公开行为、兼容性、修复与安全变化选 `visible` 并重复传入 `--entry` 逐项精确匹配本次新增的正文。内部重构、测试或工具调整经确认无外部影响可选 `internal`，写明豁免依据。脚本核对条目与声明，评审核对变更归属。预览仅输出 Markdown，标签、推送和实际发布分别取得明确授权。
