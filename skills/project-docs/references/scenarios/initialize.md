# 空项目与新系统：建立最小工程上下文

适用于尚无成体系文档或从零启动的新项目。开始前读取 [AGENTS 规范](../standards/agents.md)、[设计文档规范](../standards/design.md)、[docs 总则](../standards/docs/README.md) 和 [决策记录规范](../standards/notes.md)；涉及 HTTP OpenAPI 时补读 [API 契约](../standards/api.md)。

## 1. 盘点真实起点

核实已有项目简介、用户目标、生效指令、源码、契约草案、构建配置与已确认的技术决定。严格区分**目标设计（未实现）**、**已实现现状**与**待定事项**；配置文件中存在的脚本名称在实跑前不标为已验证。保留用户既定的语言、工具链与目录约定。

## 2. 建立最小入口与唯一所有者

1. **根与子树 `AGENTS.md`**：参考 [根指令模板](../../assets/templates/root-agents.md)，将已确认的全仓工程约束写入根 `AGENTS.md`（局部专属规则按需写入子树），补充项目定位、修改前必读条件与真实常用命令，移除所有不适用占位段落。
2. **文档规则 `docs/AGENTS.md`**：参考 [文档规则模板](../../assets/templates/docs-agents.md)，写明信息归属、只写已核实现状与按需增长要求；体量极小的项目可用简短章节表达。
3. **起步入口与设计/参考落位**：
   - 根 `README.md` 说明项目目标、当前阶段与导航入口。
   - **尚无实现时**：在 `docs/design/` 建立目标系统/模块设计与正式契约草案（SQL、OpenAPI、Schema 等），不编造尚不存在的安装或运行成功步骤。
   - **已有部分实现时**：按真实代码建立必要的 `architecture.md`、`development.md` 或模块 `README.md`；已完成的设计更新为 `implemented` 并归档至 `docs/design/archive/`（无额外追溯价值时可清理）。
4. **按需克制建档**：无实际内容时不预建空的 `subsystems/`、`cookbook/`、`user/`、`postmortem/` 目录。
5. **接入决策记录**：按 [决策记录规范](../standards/notes.md) 复用已有 ADR、询问接入 `write-notes-like-deepseek` 或建立项目内轻量决策目录；仅有真实架构/技术取舍时才创建首篇记录。
6. **落实自动检查**：按 [文档检查器](../tools/check-docs.md) 复用既有工具或交付 `scripts/check_docs.py` 与 `docs/doc-rules.json`，配置常驻文档预算与本地检查命令（已有 CI 时一并接入；含正式契约时补充契约校验命令）。

## 3. 接通与验证交付

- 核对从根 `README.md` 和 `AGENTS.md` 能顺畅到达现有设计、正式契约、当前参考与决策入口，无孤立页面、无模板占位符残留。
- 在授权范围内运行文档检查、契约校验与已列出的本地命令，写回真实采用状态，并说明当前未建的文档类别及后续触发创建的条件。
