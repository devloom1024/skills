# Skill 插槽与决策记录适配（Adapter 协议）

本 Skill 只负责项目文档的**目录协议、唯一所有者边界、`AGENTS.md` 治理与静态体检**。各专题文档的正文写作通过松耦合插槽交由本仓独立内容 Skill 承接，不在本 Skill 内绑定外部研发方法论或外部工作流工具链。

## 1. 专项内容 Skill 路由表

在初始化、迁移或漂移审计中识别出需要撰写或大幅修订以下专题内容时，优先交由对应独立内容 Skill 承接：

| 目录插槽 | 负责内容 | 对应独立 Skill |
|---|---|---|
| `docs/design/` 与正式契约草案 | 长期系统设计（实现前与落地后原位维护）、方案对比与契约草案 | `system-design` |
| `docs/architecture.md`、`docs/subsystems/`、模块 `README.md` | 已实现系统的架构、子系统与模块参考 | `system-reference` |
| `docs/standards/`（含 `defensive-patterns/`） | 编码/评审规范、防错规则与 `AGENTS.md` 摘要 | `engineering-standards` |
| `docs/development.md`、`docs/testing.md`、`docs/cookbook/`、`docs/user/` | 贡献者环境/测试/教程与产品用户指南 | `project-guides` |
| `docs/postmortem/` | 线上或研发事故时间线、根因与防复发复盘 | `incident-postmortem` |

- 若目标环境已安装对应专项 Skill，直接按其完整规范执行写作，本 Skill 负责验证落位、导航可达性与预算合规；多 Skill 协同执行初始化、迁移或审计修复闭环时，交由工作流编排（如 `project-workflow`）统一调度。
- 若环境未安装对应专项 Skill，如实告知用户建议按需安装，仅做最小目录骨架、归属映射与导航链接整理，不在本 Skill 内代写大段失准正文。

## 2. 决策记录协议适配（三级优先级与三层边界）

清晰区分三类载体，**同一项目只在 `.agents/notes/` 与 `docs/decisions/`（或 `docs/adr/`）之间选一套体系，不并存两套重叠目录**：
- **`docs/design/`（长期系统设计，默认原位维护）**：承载跨模块、新系统或重大重构的长期架构设计，保留设计原因、备选取舍、约束与演进依据；实现后核对源码并互链现状参考、正式契约、ADR、追踪与验收记录，各司其职（不放单次任务执行方案，不建 `archive/` 副本库）。
- **决策记录（推荐默认 `.agents/notes/`，或沿用既有 ADR）**：承载**难逆转技术选型的背景、真实比较过的备选方案、代价与推翻条件**；机械改动、局部 UI 调整与无取舍常规 CRUD 豁免不写。
- **单次任务执行方案（不入文档库）**：开发批次、文件清单、组件拆分与联调步骤留在会话或 PR 描述中，任务完结即失效，不进 `docs/design/`。

按以下优先级确定目标项目的决策记录协议：

### 优先级 1：复用项目既有有效协议
若仓库已有明确维护的 `.agents/notes/`、`docs/decisions/` 或 `docs/adr/` 目录与规范，直接沿用其模板、编号与生命周期，只需将其检索入口接入根或子树 `AGENTS.md`，并打通与当前参考文档的双向链接，**不强制推翻或并存第二套目录**。

### 优先级 2（推荐默认）：通过 `write-notes-like-deepseek` 承接 `.agents/notes/`
当项目尚无决策记录体系（或旧记录零散失修需统一治理）时，推荐采用 `.agents/notes/` 作为提案→决策主通道，并**直接委托外部专项 Skill [write-notes-like-deepseek](https://github.com/czm15053/write-notes-like-deepseek/tree/main/skills/write-notes-like-deepseek) 全权负责**（不重复造轮子；其目录分类、模板章节、提案→决策改写、冻结归档与校验脚本均以该 Skill 自身规范为准，本 Skill 仅负责接入 `AGENTS.md` 入口、维护双向链接并保持 `check_docs.py` 检查隔离）：
1. **探测已安装版本**：先在当前会话可用 Skill 列表、项目 `.agents/skills/` 或用户全局 Skill 目录中查找可读的 `write-notes-like-deepseek/SKILL.md`。已存在时直接按其规范执行，不另造第二套格式约束。
2. **缺失时询问接入方式**：未检测到时，向用户提供四个明确选项：**① 项目级安装 `write-notes-like-deepseek`（推荐）**、**② 全局安装 `write-notes-like-deepseek`**、**③ 不引入外部依赖，回退下方轻量 ADR（`docs/decisions/`）兜底**、**④ 本轮暂不处理决策记录**。未获用户回复前不擅自联网安装；仅做方案评估或草稿时不执行安装。
3. **执行外部安装**：用户选择项目级或全局安装后，在项目根目录运行（已知当前 CLI 的 `<agent-id>` 时可附加 `--agent <agent-id>`，全局安装加 `--global`）：
   ```sh
   npx --yes skills add czm15053/write-notes-like-deepseek --skill write-notes-like-deepseek -y
   ```
   安装完成后读取实际落盘的 `SKILL.md` 及配套校验入口，并在项目开发文档中记录所用来源仓库与版本/提交修订（避免写本机绝对路径）。若网络受限或缺少 `npx`，如实报告并询问是否改用方案 ③。

### 优先级 3：离线/零外部依赖轻量 ADR 兜底（`docs/decisions/`）
当团队选择不引入外部 Skill、处于离线环境或偏好传统单层编号 ADR 时，在 `docs/decisions/` 建立轻量 Markdown ADR（参考 MADR 精简结构）：
- **聚焦难逆转的架构级取舍**：每篇保持 1～2 页（3 分钟内可读完），使用 `0001-<topic>.md` 或 `YYYY-MM-DD-<topic>.md` 命名，包含：**状态**（`accepted` / `superseded` / `deprecated`）、**背景与决策驱动因素（Decision Drivers）**、**备选方案对比**、**最终决定与正负后果（Consequences）**、**推翻条件（何时重新评估）**以及**关联参考与实现路径**。
- **不可变历史**：决策被推翻时新建记录并将旧记录标为 `superseded by ...`，不篡改历史背景。存放在 `docs/decisions/` 下时纳入 `check_docs.py` 本地链接检查；存放在 `.agents/notes/` 下时在 `docs/AGENTS.md` 写明维护约定。

## 3. 检查隔离与双向链接

- **入口可达**：在根或子树 `AGENTS.md` 的“修改前阅读”中写明检索相关决策与规范的目录或命令。
- **双向链接**：现状参考需解释“为何不采用某方案”时链接对应决策记录；活跃决策记录链接受影响的参考文档或核心模块。
- **检查隔离**：`.agents/notes/` 与所有 `.<host>/skills` 项目级 Skill 目录已由 `check_docs.py` 默认跳过，避免与外部工具规则冲突。
