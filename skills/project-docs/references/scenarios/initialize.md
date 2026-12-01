# 初始化：建立最小文档治理骨架

适用于尚无成体系文档或从零启动的新项目。本流程专注搭好**最小常驻规则、导航骨架、检查入口与外部适配器**，不替专项内容 Skill 编造冗长正文。

## 1. 盘点真实起点

核实已有项目简介、用户目标、生效指令、源码、契约草案、构建配置与已确认的技术决定。严格区分**目标设计（未实现）**、**已实现现状**与**待定事项**；配置文件中存在的脚本名称在实跑前不标为已验证。保留用户既定的语言、工具链与目录约定。

## 2. 建立最小入口与检查闭环

1. **根与子树 `AGENTS.md`**：对照 [AGENTS 规范](../core/agents.md) 与 [根指令模板](../../assets/templates/root-agents.md)（需校准力度词时读 [写作风格与表达规范](../core/writing-style.md)），写入已确认的全仓工程约束、项目定位、条件化必读索引与真实常用命令，删除全部不适用占位段落。
2. **文档规则 `docs/AGENTS.md`**：对照 [文档规则模板](../../assets/templates/docs-agents.md) 与 [目录与导航总览](../core/overview.md)，写明信息归属、只写已核实现状与按需增长要求；体量极小的项目可用简短章节表达。
3. **根 `README.md` 与 `docs/README.md`**：建立清晰入口与导航，**不为凑齐目录预建空的 `design/`、`subsystems/`、`standards/`、`cookbook/`、`user/`、`postmortem/` 目录**。
4. **专项内容交接**：
   - 需编写起步目标设计与契约草案 → 交由 `system-design` 落位 `docs/design/`；
   - 已有源码需建立架构/模块现状文档 → 交由 `system-reference`；
   - 需编写环境准备/测试指南 → 交由 `project-guides`；
   - 需沉淀编码规范 → 交由 `engineering-standards`。
5. **接入决策记录与运行验证提示**：按 [Skill 插槽与外部适配](../core/adapters.md) 确定决策记录协议（仅有真实架构/技术取舍时才建首篇记录）；若项目缺乏可重复的应用运行验证入口，按适配约定提示一次可接入 `create-verification-skill`。
6. **落实自动检查**：按 [文档检查器接入](../core/check-docs.md) 复用既有工具或交付 `scripts/check_docs.py` 与 `docs/doc-rules.json`，配置常驻文档预算与本地/CI 检查命令。

## 3. 接通与验证交付

- 核对从根 `README.md` 和 `AGENTS.md` 能顺畅到达现有文档与决策入口，无孤立页、无模板占位符残留。
- 在授权范围内运行文档检查与已列出的本地命令，写回真实采用状态，并说明当前未建的文档类别及后续触发创建的专项 Skill。
