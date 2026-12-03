---
name: project-guides
description: >-
  Use when writing or updating step-by-step contributor development setups, testing guides,
  single-task cookbooks, or end-user documentation. Do not use for system architecture references,
  pre-implementation design proposals, or engineering rule policies.
---

# 项目操作与使用指南

为贡献者和产品用户编写**步骤清晰、结果可观察、命令经核实**的操作文档。重点回答“怎么一步步完成任务与验证成功”，不混入大段底层架构原理、设计提案或编码红线清单。

## 四类操作文档分工

| 文档位置（默认） | 目标读者与职责 | 按需加载详细规范 |
|---|---|---|
| `docs/development.md` | 贡献者：首次环境准备、日常启动/构建命令与 CI 职责概览 | [开发文档指南](references/development.md) |
| `docs/testing.md` | 贡献者：测试层级、“改什么跑什么”验证映射、隔离策略与结果解释 | [测试文档指南](references/testing.md) |
| `docs/cookbook/` | 贡献者：一篇完成一个实现、集成或维护任务的单任务教程 | [Cookbook 指南](references/cookbook.md) |
| `docs/user/` | 产品消费者/管理员/扩展开发者：按 Diátaxis 四象限区分起步、任务、参考与概念说明 | [产品使用文档指南](references/user.md) |

- **区分教程与参考**：起步与操作按前提顺序编排编号步骤，每步给可观察验证结果；日常命令与配置查询分节列出，避免在同一段落混杂长篇步骤与字段字典。
- **不越界**：跨模块接口语义归 `system-reference`，未实现方案归 `system-design`，编码规范归 `engineering-standards`，长期选型理由归决策记录（Notes / ADR）。

## 写作与核实基线（操作教程文体）

- 动作开头、祈使句为主，先给最短成功路径，进阶选项另节展开；明确区分示意代码与可直接运行的真实命令。
- 版本、命令、环境变量与脚本入口均从仓库真实配置（如 manifest、锁文件、CI、`Makefile`）核对；示例不含真实凭据或密钥。
- 在授权范围内尽可能实跑关键命令，受环境或权限限制未能实跑的步骤如实标注，绝不编造成功输出。

## 可选外部增强（协议适配器，非前置依赖）

- **表达清洗**：操作指南定稿前，若环境已安装 `unslop`，可选运行一次以去除冗长套话和含糊修饰。

## 执行流程

1. **确认读者、入口与宿主规范**：优先读取目标项目 `AGENTS.md` 与 `docs/AGENTS.md`（若存在）以确认主语言、路径约定与站点/导航结构；区分只读审计与授权修改。
2. **锁定对应指南类型**：按上方分工表一跳读取本次触及的叶子规范；已有同义教程时更新原文，不新建竞争副本。
3. **核对真实配置与实跑验证**：对照真实脚本、测试入口与产品界面编写前提、步骤、预期结果及常见失败恢复方法。
4. **同步导航与检查**：新增或移动页面时更新目录 `README.md` 或入口链接；若项目已接入 `scripts/check_docs.py`，运行其核查链接与占位符。

## 交付要求

说明编写或更新的指南路径、目标读者、核对过的配置文件或脚本依据、实跑验证过的命令结果以及未在当前环境运行的步骤边界。
