# Devloom Skills

面向 AI 编程助手的可复用 Skill，支持项目文档管理、代码简化、代码评审和工作流编排。

## Skills

| Skill | 介绍 |
| --- | --- |
| [project-docs](skills/project-docs/SKILL.md) | 用 AGENTS 常驻规则、前置设计文档、正式契约、docs 与模块参考及决策记录管理工程上下文，覆盖新系统设计、空项目初始化、旧项目迁移和开发后维护（决策记录支持复用项目既有 ADR 或接入 write-notes-like-deepseek）。 |
| [code-simplification](skills/code-simplification/SKILL.md) | 依据实际调用与维护成本识别简化机会，在授权范围内实施并验证。 |
| [code-review](skills/code-review/SKILL.md) | 评审指定范围的改动，报告有证据的缺陷、验证缺口与建议。 |
| [project-workflow](skills/project-workflow/SKILL.md) | 按 YAML 工作流串联多个 Skill，支持三值条件路由、独立子会话评审与有界修复闭环。 |

## 安装

通过 `npx skills` 安装，在交互中选择所需 Skill、agent 和安装范围：

```sh
npx skills add devloom1024/skills
```

## 开发与自检

修改 Skill 文档、工作流示例或配套脚本后，在仓库根目录运行零依赖自检套件（校验 Frontmatter、`openai.yaml` 同步、本地链接与标题锚点、语料泄漏及脚本回归测试）：

```sh
python3 scripts/lint_skills.py
```
