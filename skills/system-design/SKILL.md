---
name: system-design
description: >-
  Use when designing a new system, subsystem, complex module, or formal contract change before
  implementation, or when reconciling and maintaining long-lived design documents in place after
  implementation while handling explicit one-off temporary drafts under retention rules. Do not
  use for documenting already-implemented architecture, routine bug fixes, or prose-only
  copyediting.
---

# 系统与方案设计

在写代码前对齐**跨模块、新系统或重大重构**的目标边界、数据所有权、备选方案取舍、正式契约草案与验收标准，并在落地后按统一生命周期规则原位维护长期设计。项目既有 `AGENTS.md`、文档维护协议与 `doc-rules.json` 规则优先于以下通用默认。

**实现状态与保留策略分开**：默认长期设计在 `docs/design/`（或项目映射设计域）原位维护，绝不提前改写现状参考文档，也不将单次任务执行计划塞入 `docs/design/`；落地时核对真实实现、保留原因/备选取舍/约束与演进依据，并与正式契约、现状参考、ADR、追踪和验收记录各司其职。未分类或冲突文档保留并标待核实；仅明确的一次性临时材料在有效信息有承接、引用已修复、授权明确时可清理。

## 文档边界与生命周期分工

| 载体 | 准入门槛与唯一职责 | 落地后处置 |
|---|---|---|
| `docs/design/`（长期系统设计，默认 `retain`） | 跨模块协作、新系统起步、复杂状态机或重大契约变更的目标与演进设计（分离声明实现状态与保留策略）；严禁提前改写 `docs/architecture.md`、`docs/subsystems/` 或模块 `README.md` | **默认原位维护**：核对真实实现、更新实现状态、同步稳定事实至 `system-reference` 与正式契约，原位保留原因、备选取舍、约束与演进依据，互链实现、契约、ADR、追踪与验收记录（不建 `docs/design/archive/` 副本库） |
| 决策记录（`.agents/notes/` 或项目既有 ADR） | 承载难逆转技术选型的驱动因素、备选代价、最终决定与推翻条件 | 按项目选定的决策记录协议独立维护，与长期设计互链各司其职 |
| 正式契约、追踪与验收记录 | `api/openapi/` 等机器可读契约、路线图/任务追踪源、独立验证与验收记录 | 分别由权威契约工具链、追踪源与验收基线维护，设计文档链接引用而非复制正文 |
| 明确的一次性临时材料与会话内执行方案 | 常规单功能开发批次/文件清单留在会话或 PR 描述中（不入 `docs/design/`）；确已落盘且显式标为 `temporary` 的一次性临时稿仅服务短期探索 | 仅在**有效信息有承接、全仓引用已修复、清理授权明确**三条件全满足时可清理；未分类或存在声明/规则冲突的文档一律保留原位并标 `待核实`（`needs-verification`） |

被终止或取代的长期设计默认原位更新实现状态为 `superseded` 或 `deprecated` 并链接替代设计或 ADR，保留推翻原因与演进依据；仅明确标记为 `temporary` 的一次性草稿在满足全部清理条件后方可删除。

## 按需加载参考与模板

- **设计结构、分层与生命周期**：[目标设计规范](references/design-guide.md)
- **HTTP OpenAPI 模块化契约**（仅涉及对外或跨服务 HTTP OpenAPI 时读取）：[HTTP API 契约](references/api-contract.md)
- **最小文档骨架**：[目标设计模板](assets/templates/design-doc.md)

## 执行流程

1. **先判准入门槛与落位**：先查项目 `AGENTS.md`、`docs/AGENTS.md` 与 `doc-rules.json`（若有），沿用项目既有目录、语种、状态词表与保留策略；再判断本任务属于「长期系统设计（`docs/design/`，默认 `retain`）」「纯决策取舍（交由项目决策记录协议处理）」还是「单次任务执行方案（会话内呈现、不建 `docs/design/`）」，绝不为常规局部改造凑形式强建设计文档。
2. **核实现状基线**：读取受影响源码、正式契约、测试与历史决策，明确当前真实约束；显式区分「当前现状」与「目标方案」，严禁将未验证假设写成事实。
3. **完成设计论证与契约草案**：参照 [目标设计规范](references/design-guide.md) 显式分离声明实现状态与保留策略，明确目标与非目标、模块边界与数据所有权、失败恢复/并发/权限/兼容约束、真实比较过的备选方案与代价及演进依据；涉及接口或数据结构变更时同步起草正式契约（HTTP 场景见 [HTTP API 契约](references/api-contract.md)），正文不手抄完整字段清单。
4. **声明验收与落地维护**：写明可验证的验收条件，以及实现落地后原位核对实现与更新的互链清单（现状参考交由 `system-reference`、正式契约、项目决策记录、追踪与验收记录）；若确为显式标记 `temporary` 的一次性临时稿，另注明承接落点、引用修复范围与待授权清理条件。

## 交付要求

说明落位判定（长期设计 / 决策提案 / 会话内方案 / 临时稿）、实现状态与保留策略声明、路径、关联正式契约草案、主要备选方案与代价、未决取舍项，以及落地后的实现核对与互链清单（未分类或冲突文档标 `待核实` 保留，仅满足条件且获授权的临时稿列清理项）；写作开门见山，剔除空泛套话，显式标注待确认假设。
