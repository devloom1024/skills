# Skill 插槽与外部适配（Adapter 协议）

本 Skill 只负责项目文档的**目录协议、唯一所有者边界、`AGENTS.md` 治理与静态体检**。各类专项内容写作与外部工程能力通过松耦合插槽接入，**不强绑外部仓库，也允许目标项目按需选装**。

## 1. 专项内容 Skill 路由表

在初始化、迁移或漂移审计中识别出需要撰写或大幅修订以下专题内容时，优先交由对应独立 Skill 承接：

| 目录插槽 | 负责内容 | 对应独立 Skill | 可选外部增强（按需探测） |
|---|---|---|---|
| `docs/design/` 与正式契约草案 | 实现前目标设计、方案对比与契约草案 | `system-design` | `how`、`why`、`architect`、`arena` |
| `docs/architecture.md`、`docs/subsystems/`、模块 `README.md` | 已实现系统的架构、子系统与模块参考 | `system-reference` | `how`、`unslop` |
| `docs/standards/`（含 `defensive-patterns/`） | 编码/评审规范、防错规则与 `AGENTS.md` 摘要 | `engineering-standards` | `correct` |
| `docs/development.md`、`docs/testing.md`、`docs/cookbook/`、`docs/user/` | 贡献者环境/测试/教程与产品用户指南 | `project-guides` | `unslop` |
| `docs/postmortem/` | 线上或研发事故时间线、根因与防复发复盘 | `incident-postmortem` | — |

- 若目标环境已安装对应专项 Skill，直接按其完整规范执行写作，本 Skill 负责验证落位、导航可达性与预算合规。
- 若环境未安装对应专项 Skill，如实告知用户建议按需安装，仅做最小目录骨架、归属映射与导航链接整理，不在本 Skill 内代写大段失准正文。

## 2. 决策记录协议适配（三级优先级）

决策记录（Agent Notes / ADR）专门保存**重要技术选择的背景、真实比较过的备选方案、取舍代价与后续推翻条件**。按以下优先级确定目标项目的决策记录协议：

### 优先级 1：复用项目既有有效协议
若仓库已有明确维护的 ADR / RFC / Notes 目录与规范（如 `docs/adr/`），直接沿用其模板、编号与生命周期，只需将其检索入口接入根或子树 `AGENTS.md`，并打通与当前参考文档的双向链接，**不强制推翻或重迁为外部格式**。

### 优先级 2：默认推荐接入 `write-notes-like-deepseek`
当项目尚无决策记录体系（或旧记录零散失修需统一治理）时，推荐使用 [write-notes-like-deepseek](https://github.com/czm15053/write-notes-like-deepseek/tree/main/skills/write-notes-like-deepseek)：
1. **探测已安装版本**：先在当前会话可用 Skill 列表、项目 `.agents/skills/` 或用户全局 Skill 目录中查找可读的 `write-notes-like-deepseek/SKILL.md`。已存在时直接遵循其分类、冻结协议与校验脚本。
2. **缺失时询问接入方式**：未检测到时，向用户提供四个明确选项：**① 项目级安装外部 Skill**、**② 全局安装外部 Skill**、**③ 使用项目自包含轻量 ADR 规范（无需外部依赖）**、**④ 本轮暂不处理决策记录**。未获用户回复前不擅自联网安装；仅做方案评估或草稿时不执行安装。
3. **执行外部安装**：用户选择项目级或全局安装后，在项目根目录运行（已知当前 CLI 的 `<agent-id>` 时可附加 `--agent <agent-id>`，全局安装加 `--global`）：
   ```sh
   npx --yes skills add czm15053/write-notes-like-deepseek --skill write-notes-like-deepseek -y
   ```
   安装完成后读取实际落盘的 `SKILL.md` 及配套校验入口，并在项目开发文档中记录所用来源仓库与版本/提交修订（避免写本机绝对路径）。若网络受限或缺少 `npx`，如实报告并询问是否改用方案 ③。

### 优先级 3：项目自包含轻量 ADR 兜底
当用户选择不引入外部依赖或处于离线环境时，可在 `docs/decisions/`（或 `.agents/notes/`）建立轻量 Markdown 决策记录（参考 MADR 精简结构）：
- **聚焦难逆转的架构级取舍**：每篇保持 1～2 页（3 分钟内可读完），使用 `YYYY-MM-DD-<topic>.md` 或顺序编号 `0001-<topic>.md` 命名，包含：**状态**（`accepted` / `superseded` / `deprecated`）、**背景与决策驱动因素（Decision Drivers）**、**备选方案对比**、**最终决定与正负后果（Consequences）**、**推翻条件（何时重新评估）**以及**关联参考与实现路径**。
- **不可变历史**：决策被推翻时新建记录并将旧记录标为 `superseded by ...`，不篡改历史背景。存放在 `docs/` 下时纳入 `check_docs.py` 本地链接检查；存放在 `.agents/notes/` 下时在 `docs/AGENTS.md` 写明维护约定。

## 3. 应用运行验证能力适配（初始化可选建议）

初始化或审计项目时，若发现目标仓库缺乏脚本化、可重复的真实应用验证入口（例如无 `verify-*` Skill 且测试文档未覆盖端到端运行验证），可向用户**提示一次**：若环境已安装 `create-verification-skill`，可用其为项目生成专属运行验证 Skill，并将验证入口登记到 `AGENTS.md` 与 `docs/testing.md`。用户拒绝或环境未安装时直接跳过，不阻塞文档治理交付。

## 4. 检查隔离与双向链接

- **入口可达**：在根或子树 `AGENTS.md` 的“修改前阅读”中写明检索相关决策与规范的目录或命令。
- **双向链接**：现状参考需解释“为何不采用某方案”时链接决策记录；活跃决策记录链接受影响的参考文档或核心模块。
- **检查隔离**：`.agents/notes/` 与所有 `.<host>/skills` 项目级 Skill 目录已由 `check_docs.py` 默认跳过，避免与外部工具规则冲突。
