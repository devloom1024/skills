---
name: system-reference
description: >-
  Use when writing, updating, or auditing factual documentation for already-implemented system
  architecture, cross-module subsystems, or per-module README references after code changes. Do not
  use for pre-implementation design proposals, step-by-step tutorials, or coding standard policies.
---

# 已实现系统现状参考文档

以真实源码、配置与消费者为依据，维护描述**当前已实现系统事实**的三层参考文档。严禁将尚未落地的目标设计写进现状文档，也不逐行翻译代码或手抄正式契约。

## 三层唯一所有者分工

| 层级与默认位置 | 职责边界 | 按需加载详细规范 |
|---|---|---|
| 全局架构图谱 `docs/architecture.md` | 鸟瞰图、粗粒度代码地图（Codemap）、架构不变量、关键请求/数据流与扩展点 | [架构参考](references/architecture.md) |
| 跨模块子系统 `docs/subsystems/` | 子系统类型、接口语义、状态机、提交点、并发/取消/恢复与兼容保证 | [子系统参考](references/subsystems.md) |
| 单模块参考 `<module>/README.md` | 单个包/服务的用途、调用示例、配置项默认值与副作用、必要设计与已知限制 | [模块参考](references/module-readme.md) |

- **时态与单一真相源**：尚未落地的方案归 `docs/design/`（交由 `system-design`）；实现完成后，将稳定事实提炼迁入本处三层所有者，由原设计进入删除或只读归档，后续迭代只更新本处与正式契约。
- **不重复抄写**：正式契约（OpenAPI / Protobuf / SQL / Schema）或代码生成文档已有权威定义时，只解释语义、边界与失败后果并链接来源；长期架构取舍理由链接决策记录（Notes / ADR）。

## 写作基线（查询参考文体）

- 采用客观第三人称现在时，开门见山交代能力、前提、默认值、副作用与失败后状态；删去套话首尾与开发流水账。
- 命令、字段名、配置键与默认值均核对真实代码与配置，未实跑验证的示例或受限边界如实说明。

## 可选外部增强（协议适配器，非前置依赖）

- **陌生代码走查**：环境已安装 `how` 时，可先调用其梳理子系统运行流与分层归属，再对照源码核实落盘。
- **表达精炼**：长篇参考定稿前，环境已安装 `unslop` 时可选执行一轮去套话清洗。

## 执行流程

1. **确认范围与宿主约定**：优先读取目标项目 `AGENTS.md` 与 `docs/AGENTS.md`（若存在）以确认主语言、路径约定与导航入口；区分只读漂移审计与授权修改。
2. **锁定受影响层级**：根据本次代码或契约变更，只读取并更新受影响的对应参考层级；纯内部重构未改变对外语义、配置、架构或扩展点时无需凑数修改。
3. **核对真实实现与消费者**：顺着真实入口、配置解析与下游调用方验证文档陈述，区分已核实现状与未验证缺口。
4. **同步导航与链接**：新增或重命名参考页时同步更新上级索引与交叉链接；若项目已接入 `scripts/check_docs.py`，运行其核查链接与篇幅预算。

## 交付要求

说明更新或审计的文档层级与文件路径、核对过的源码/契约依据、关联迁移或归档提示、实际运行的检查命令结果与未验证边界。
