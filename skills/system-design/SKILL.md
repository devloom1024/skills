---
name: system-design
description: >-
  Use when designing a new system, subsystem, complex module, or formal contract change before
  implementation, or when handing off and retiring completed design documents after implementation.
  Do not use for documenting already-implemented architecture, routine bug fixes, or prose-only
  copyediting.
---

# 实现前系统与方案设计

在写代码前对齐**跨模块、新系统或重大重构**的目标边界、数据所有权、备选方案取舍、正式契约草案与验收标准。**`docs/design/` 只拥有尚未实现或实施中的长期目标蓝图**，绝不提前改写现状参考文档，也不承载单次任务的执行计划。

项目约定长期维护的原设计按域映射原位更新，记录设计状态并回链实现与证据。下文删除规则仅适用于临时蓝图。

## 三层文档边界与核心时态

| 载体 | 准入门槛与唯一职责 | 落地后处置 |
|---|---|---|
| `docs/design/`（高门槛活跃蓝图） | 仅限跨模块协作、新系统起步、复杂状态机或重大契约变更的未实现/实施中长期目标蓝图（`draft` / `proposed` / `accepted` / `in-progress`）；严禁提前改写 `docs/architecture.md`、`docs/subsystems/` 或模块 `README.md` | 稳定事实交接至 `system-reference` 与正式契约，长期选型理由沉淀进决策记录，随后**直接删除原蓝图**（不建 `docs/design/archive/`，原始全文由 Git 历史保留） |
| 决策记录（`.agents/notes/` 或项目既有 ADR） | 承载中等以上改造中难逆转的技术提案与选型取舍（Why & Alternatives），不堆砌琐碎实施步骤 | 按项目选定的决策记录协议（外部 Notes Skill 或既有 ADR）完成落地收口，只保留长期决策理由 |
| 单次任务执行方案（不入 `docs/design/`） | 常规单功能接入或存量优化的开发批次、文件清单、组件拆分与联调步骤 | 保留在会话或 PR 描述中，随任务完成失效，**绝不写入 `docs/design/`** |

被终止或取代的蓝图，若否决理由能防止后续重踩坑则提炼进决策记录，随后同样**直接删除原草稿**，不在工作树保留只读设计副本。

## 按需加载参考与模板

- **设计结构、分层与生命周期**：[目标设计规范](references/design-guide.md)
- **HTTP OpenAPI 模块化契约**（仅涉及对外或跨服务 HTTP OpenAPI 时读取）：[HTTP API 契约](references/api-contract.md)
- **最小文档骨架**：[目标设计模板](assets/templates/design-doc.md)

## 执行流程

1. **先判准入门槛与落位**：先判断本任务属于「长期蓝图（`docs/design/`）」「纯决策取舍（交由项目决策记录协议处理）」还是「单次任务执行方案（会话内呈现、不建 `docs/design/`）」。若目标项目存在 `docs/AGENTS.md` 或既有设计目录，遵循其路径、语种与导航约定；绝不为常规局部改造凑形式强建设计文档。
2. **核实现状基线**：读取受影响源码、正式契约、测试与历史决策，明确当前真实约束；显式区分「当前现状」与「目标方案」，严禁将未验证假设写成事实。
3. **完成设计论证与契约草案**：参照 [目标设计规范](references/design-guide.md) 明确目标与非目标、模块边界与数据所有权、失败恢复/并发/权限/兼容约束、真实比较过的备选方案与代价；涉及接口或数据结构变更时同步起草正式契约（HTTP 场景见 [HTTP API 契约](references/api-contract.md)），正文不手抄完整字段清单。
4. **声明验收与收尾清理**：写明可验证的验收条件，以及实现落地后需同步更新的现状参考（交由 `system-reference`）、正式契约、项目决策记录与原蓝图删除清单。

## 交付要求

说明落位判定（蓝图 / 决策提案 / 会话内方案）、文档状态与路径、关联正式契约草案、主要备选方案与代价、未决取舍项，以及实现后的交接与删除清单；写作开门见山，剔除空泛套话，显式标注待确认假设。
