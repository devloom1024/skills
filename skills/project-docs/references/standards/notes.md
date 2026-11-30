# 决策记录与外部 Notes 接入

## 职责边界

决策记录（Agent Notes / ADR）专门保存**重要技术选择的背景、真实比较过的备选方案、取舍代价与后续推翻条件**。
- 当前行为、接口契约与日常操作归 [docs 与模块参考](../docs/overview.md) 及正式契约来源。
- 临时待办清单、日常显而易见的小改动和对话流水账不写入决策记录。

## 协议适配优先级（Adapter 模式）

为兼顾团队既有资产、统一治理体验与离线/内网环境可用性，按以下顺序确定目标项目的决策记录协议：

### 1. 优先复用项目既有有效协议
若仓库已有明确维护的 ADR / RFC / Notes 目录与规范（如 `docs/adr/`），直接沿用其模板、编号与生命周期，只需将其检索入口接入根或子树 `AGENTS.md`，并打通与当前参考文档的双向链接，**不强制推翻或重迁为外部格式**。

### 2. 默认推荐接入 `write-notes-like-deepseek`
当项目尚无决策记录体系（或旧记录零散失修需统一治理）时，推荐使用 [write-notes-like-deepseek](https://github.com/czm15053/write-notes-like-deepseek/tree/main/skills/write-notes-like-deepseek)：
1. **探测已安装版本**：先在当前会话可用 Skill 列表、项目 `.agents/skills/` 或用户全局 Skill 目录中查找可读的 `write-notes-like-deepseek/SKILL.md`。已存在时直接读取并遵循其分类、冻结协议与校验脚本。
2. **缺失时询问接入方式**：未检测到时，向用户提供四个明确选项：**① 项目级安装外部 Skill**、**② 全局安装外部 Skill**、**③ 使用项目自包含轻量 ADR 规范（无需外部依赖）**、**④ 本轮暂不处理决策记录**。未获用户回复前不擅自联网安装；仅做方案评估或草稿时不执行安装。
3. **执行外部安装**：用户选择项目级或全局安装后，在项目根目录运行（已知当前 CLI 的 `<agent-id>` 时可附加 `--agent <agent-id>`，全局安装加 `--global`）：
   ```sh
   npx --yes skills add czm15053/write-notes-like-deepseek --skill write-notes-like-deepseek -y
   ```
   安装完成后读取实际落盘的 `SKILL.md` 及配套校验入口，并在项目开发文档中记录所用来源仓库与版本/提交修订（避免写本机绝对路径）。若网络受限或缺少 `npx`，如实报告并询问是否改用方案 ③。

### 3. 项目自包含轻量 ADR 兜底
当用户选择不引入外部依赖或处于离线环境时，可在 `docs/decisions/`（或 `.agents/notes/`）建立轻量 Markdown 决策记录：
- 每篇聚焦单一决策，使用 `YYYY-MM-DD-<topic>.md` 命名，包含：**状态**（`accepted` / `superseded` / `deprecated`）、**背景与约束**、**备选方案对比**、**最终决定与代价**、**关联参考与实现路径**。
- 决策被推翻时新建记录并将旧记录标为 `superseded by ...`，不篡改历史背景。若存放在 `docs/` 下，纳入 `check_docs.py` 本地链接检查；若存放在 `.agents/notes/` 下，在 `docs/AGENTS.md` 写明维护约定。

## 项目接通与维护要求

- **入口可达**：在根或子树 `AGENTS.md` 的“修改前阅读”中写明检索相关决策的目录或命令。
- **双向链接**：当前参考需要解释“为什么不采用某方案”时链接对应决策记录；活跃决策记录链接受影响的参考文档或核心模块。
- **检查隔离**：使用外部 Notes Skill 时，其专属目录（`.agents/notes/`）和已安装 Skill 目录（`.agents/skills/` 等）已由 `check_docs.py` 默认跳过，按外部 Skill 自带工具独立校验，避免规则冲突。
