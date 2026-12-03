---
name: incident-postmortem
description: >-
  Use when documenting a production or engineering incident postmortem with evidence-backed
  timelines, root-cause and detection-gap analysis, and verifiable follow-up actions. Do not use
  for routine bug fixes, speculative blame, or duplicating live system reference docs.
---

# 事故复盘

客观记录已发生的线上或研发事故，查清**触发机制、根本原因、测试/工具为何漏检及可验证的防复发措施**。复盘重在系统性改进，不追责个人，也不成为当前接口或规范的第二份正文。

## 创建门槛与核心红线

- **按门槛创建**：仅用于机制隐蔽、暴露系统性验证缺口且重查代价高的事故；日常显而易见的局部 Bug 修复不自动生成复盘文档。
- **无责（Blameless）与系统性归因**：聚焦系统、工具与流程为何允许故障发生并放大，**禁止归因于“人为失误”或追责个人**；同时记录本次起作用的「有效防护（做对的部分）」。
- **严守确定性边界**：全文显式区分**已证实事实**（附监控、日志、转储、提交等证据）、**推测**与**未知项**；**严禁从最终修复代码倒推编造事故经过**。
- **反哺但不越界**：防复发行动项写明可观察完成条件与未完成状态；由此沉淀的长期防错规则交由 `engineering-standards` 写入 `docs/standards/` 与 `AGENTS.md`，系统现状变更交由 `system-reference`，重大架构选型交由决策记录（Notes / ADR），复盘仅链接这些产物。

## 按需加载参考与模板

- **复盘结构、命名与证据范例**：[事故复盘规范](references/postmortem-guide.md)
- **最小复盘文档骨架**：[事故复盘模板](assets/templates/postmortem.md)

## 执行流程

1. **确认落位与证据起点**：优先遵守项目 `docs/AGENTS.md` 约定的复盘目录与命名（默认 `docs/postmortem/YYYY-MM-DD-<topic>.md`）；收集可用的时间线日志、告警、故障快照、修复提交与测试记录，明确哪些关键证据已缺失。
2. **还原时间线与因果链**：区分直接触发条件、根本原因与促成因素，单独分析“为何现有测试、静态检查、评审或监控未能提前拦截”。
3. **制定可验证防复发措施**：每项措施给出清晰的可观察完成条件；已落地项注明验证证据，未执行项保持未完成复选框，不虚构未完成的改进或不存在的审批角色。
4. **收尾联动与检查**：多个事件通过 `docs/postmortem/README.md` 导航（不复制正文时间线）；列出需交由 `engineering-standards`、`system-reference` 或决策记录承接的后续同步项。若项目已接入 `scripts/check_docs.py`，运行其检查链接完整性。

## 交付要求

说明复盘文件路径、核心影响与根因摘要、已证实证据与未证实/未知边界、防复发措施状态，以及需要同步回长期规范或现状参考的联动项。
