# 文档检查器接入与配置

## 接入目标项目

**优先复用项目已有等效检查工具，不制造重复入口。** 若现有工具未覆盖必要入口文件、本地链接、模板占位符或常驻文档预算，将本 Skill 的 `scripts/check_docs.py` 复制到目标项目的 `scripts/check_docs.py`（项目已有统一脚本目录或命名约定时沿用，注意避免覆盖无关同名脚本）。

默认交付组成：

```text
scripts/check_docs.py       # Python 3.10+ 纯标准库只读检查脚本
docs/doc-rules.json         # 必读入口、额外排除项与常驻文档预算配置
<本地检查命令入口>           # Makefile / package.json / 根或 docs AGENTS.md
<现有 CI 工作流>            # 已有 CI 时接入同一命令并保持非零退出码阻断
```

在目标项目根目录运行：

```sh
python3 scripts/check_docs.py . --config docs/doc-rules.json --json
```

- **独立可移植**：交付后的脚本与配置纳入目标项目版本管理，运行时不依赖执行者本机是否安装了本 Skill。在脚本头部注释或工具说明中记录**上游 Skill 来源仓库与修订版本**（可取自项目 `skills-lock.json` 中 `project-docs` 的 `source` 与 `commit`，不要误填目标项目自身的本地提交号），便于后续比对升级。
- **CI 触发范围**：已有 CI 时，让文档、`AGENTS.md`、脚本与配置变更（以及被文档链接引用的目标删除）触发检查，不使用 `|| true` 吞掉失败状态；无 CI 的仓库只配置本地命令，不强建 CI 平台骨架。

## 配置文件与篇幅预算

正式采用时显式创建 `docs/doc-rules.json`（省略 `--config` 仅用于临时摸底，默认检查 `AGENTS.md` 与 `docs/AGENTS.md` 且无预算上限）：

```json
{
  "required_files": ["AGENTS.md", "docs/AGENTS.md"],
  "exclude": ["fixtures/**", "vendor-docs/**"],
  "budgets": {
    "AGENTS.md": {"metric": "mixed", "max": 1800},
    "docs/AGENTS.md": {"metric": "mixed", "max": 1200}
  }
}
```

- **字段校验与一致性**：仅允许 `required_files`、`exclude`、`budgets` 三个顶层键；路径必须为规范的仓库相对 POSIX 路径，禁止 `..` 越界；被列入 `required_files` 或 `budgets` 的文件若同时命中排除规则会直接报错（防止误屏蔽受管文档）。凡列入 `budgets` 的核心常驻入口文件（如 `AGENTS.md`、`docs/AGENTS.md`、`docs/architecture.md` 等），应当同步列入 `required_files`，避免入口被误删时仅跳过预算检查。
- **计量口径**：`words` 按空白分词计量纯英文文档；`mixed` 按“单个 CJK 字符 + 非 CJK 词数”计量中文或中英混排文档（覆盖含代码块在内的全文，不等同于模型 Token 数）。预算按确切文件路径逐一配置，新增或移动常驻文档时同步更新（超限处置原则见 [目录与导航总览](overview.md#篇幅与自动检查)）。

## 正式契约检查衔接

`check_docs.py` 只负责 Markdown 文档。当项目包含正式契约时，应在本地检查入口及已有 CI 中串联对应工具链校验：
- **HTTP OpenAPI**：校验拆分 YAML 语法、外部 `$ref` 解析、`openapi.bundle.yaml` 新鲜度及路由/契约一致性（契约规范见独立 Skill `system-design`）。
- **Protobuf / GraphQL / JSON Schema / SQL**：复用项目既有的 `buf lint`、schema 编译器或迁移演练命令，区分静态契约通过与运行时集成通过。

## 检查边界与默认排除

- **已覆盖项**：必读文件存在性、显式文件篇幅预算、正文未填占位符（`{{...}}`、`待填写`、行首/冒号/括号/表格形式的 `TODO` 与 `TBD`，自动忽略代码块与普通散文讨论）、行内与引用式本地文件/图片链接存在性及越界拦截。
- **未覆盖项**：不解析完整 CommonMark / MDX 扩展，**不校验 `#anchor` 标题锚点、外部 HTTP 链接、构建后站点路由或正文语义准确性**，这些需在审计或评审时单独核对。
- **默认跳过路径**：
  - 通用构建与依赖目录：`.git`、`.cache`、`node_modules`、`vendor`、`.venv`、`venv`、`__pycache__`、`dist`、`build`、`target`、`coverage`、`.generated`，以及任何符号链接/junction 目录。
  - 独立治理路径：`.agents/notes`（由外部 Notes 工具或独立规则校验），以及所有 `.<host>/skills` 项目级 Skill 安装目录（如 `.agents/skills`、`.claude/skills`、`.codex/skills`、`.cursor/skills`、`.gemini/skills`、`.github/skills`、`.opencode/skills`、`.windsurf/skills` 等，避免扫描第三方或本套件自带的 `assets/templates/` 触发占位符误报）。其他自定义生成目录可在 `exclude` 中显式声明（支持 `dir/**` 及通配符）。
- **退出码**：`0` 表示扫描范围内无错误；`1` 表示存在文档错误；`2` 表示配置非法或文件读取异常。

## 升级维护

日常检查直接运行目标项目内的 `scripts/check_docs.py`。后续升级脚本时，先对比项目内版本是否有合法定制，验证 `docs/doc-rules.json` 与退出码兼容后再更新。
