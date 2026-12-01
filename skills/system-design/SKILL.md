---
name: system-design
description: >-
  Use when designing a new system, subsystem, complex module, or formal contract change before
  implementation, or when transitioning completed design documents to archive. Do not use for
  documenting already-implemented architecture, routine bug fixes, or prose-only copyediting.
---

# 实现前系统与方案设计

在写代码前对齐目标边界、数据所有权、备选方案取舍、正式契约草案与验收标准。**设计文档只拥有“尚未实现或实施中的目标方案”**，绝不提前改写描述现状的架构或模块参考文档。

## 核心时态边界（单一真相源）

| 生命周期阶段 | `docs/design/` 的职责 | 与现状文档的关系 |
|---|---|---|
| 实现前 / 实施中（`draft` / `proposed` / `accepted` / `in-progress`） | 活跃目标真相源：记录目标、边界、取舍、契约草案与验收条件 | 严禁提前将未落地组件写入 `docs/architecture.md`、`docs/subsystems/` 或模块 `README.md` |
| 实现完成收尾（`implemented`） | 提炼稳定事实交接至 `system-reference` 与正式契约，重要取舍写入决策记录；原稿无额外追溯价值则**删除**，有追溯价值则补充现状链接并移入只读冷区 `docs/design/archive/` | 现行真相源切换至现状参考与正式契约，后续迭代不再修改 `archive/` |
| 终止或取代（`superseded` / `rejected` / `abandoned`） | 移入 `docs/design/archive/` 保留否决背景，或提炼否决理由进决策记录后清理草稿 | `archive/` 仅作历史档案，不作为现行接口或行为依据 |

## 按需加载参考与模板

- **设计结构、分层与生命周期**：[目标设计规范](references/design-guide.md)
- **HTTP OpenAPI 模块化契约**（仅涉及对外或跨服务 HTTP OpenAPI 时读取）：[HTTP API 契约](references/api-contract.md)
- **最小文档骨架**：[目标设计模板](assets/templates/design-doc.md)

## 可选外部增强（协议适配器，非前置依赖）

- **现状与历史摸底**：环境已安装 `how` / `why` 时，可先调用其查明现有系统运行流与历史约束，否则直接读取源码与提交记录核实。
- **接口定形与方案竞比**：跨复杂边界定类型与签名时，若环境可用 `architect` 或 `arena`，可按需联动细化边界或对比多套方案，再收敛为正式设计文档。
- **长期架构选型沉淀**：重大取舍按项目既有 ADR、已安装的外部 Notes Skill（如 `write-notes-like-deepseek`）或项目内轻量决策目录记录。

## 执行流程

1. **确认落位与只读授权**：若目标项目存在 `docs/AGENTS.md` 或既有设计目录，遵循其路径、语种与导航约定；否则默认落位 `docs/design/`。区分只读方案评审与授权写盘，简单局部改动不为凑形式强建设计文档。
2. **核实现状基线**：读取受影响源码、正式契约、测试与历史决策，明确当前真实约束；显式区分「当前现状」与「目标方案」，严禁将未验证假设写成事实。
3. **完成设计论证与契约草案**：参照 [目标设计规范](references/design-guide.md) 明确目标与非目标、模块边界与数据所有权、失败恢复/并发/权限/兼容约束、真实比较过的备选方案与代价；涉及接口或数据结构变更时同步起草正式契约（HTTP 场景见 [HTTP API 契约](references/api-contract.md)），正文不手抄完整字段清单。
4. **声明验收与收尾交接**：写明可验证的验收条件，以及实现落地后需同步更新的现状参考（交由 `system-reference`）、正式契约、决策记录与设计归档处置。

## 交付要求

说明目标设计状态、落位路径、关联正式契约草案、主要备选方案与代价、未决取舍项，以及实现后的交接与归档清单；写作开门见山，剔除空泛套话，显式标注待确认假设。
