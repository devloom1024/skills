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

省略 `--config` 时默认检查 `AGENTS.md` 与 `docs/AGENTS.md`，无预算上限。已有规则文件可用 `--config` 指定，路径相对项目根或使用绝对路径。以下是默认布局的配置示例。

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

- **字段校验与一致性**：支持 `required_files`、`exclude`、`budgets` 和可选的 `domains`、`generated_blocks`、`lifecycle`，拒绝未知或重复键；路径必须为规范的仓库相对 POSIX 路径，禁止 `..` 越界；被列入 `required_files` 或 `budgets` 的文件若同时命中排除规则会直接报错（防止误屏蔽受管文档）。凡列入 `budgets` 的核心常驻入口文件（如 `AGENTS.md`、`docs/AGENTS.md`、`docs/architecture.md` 等），应当同步列入 `required_files`，避免入口被误删时仅跳过预算检查。
- **计量口径**：`words` 按空白分词计量纯英文文档；`mixed` 按“单个 CJK 字符 + 非 CJK 词数”计量中文或中英混排文档（覆盖含代码块在内的全文，不等同于模型 Token 数）。预算按确切文件路径逐一配置，新增或移动常驻文档时同步更新（超限处置原则见 [目录与导航总览](overview.md#篇幅与自动检查)）。

## 沿用项目目录与生成源

[配置示例](../../assets/templates/doc-rules.json) 分别登记行为规范、实现状态、验证证据、设计、ADR、路线图和任务源。按项目规则替换目录与必读入口，合并已有预算和排除项。`required_files` 用于 Markdown，追踪数据单独声明为文件域。

- `domains` 每项用唯一 `name` 表示正文归属，任选 `directory` 或 `file` 指定仓库内的字面路径。目录应有实际扫描的 Markdown，文件应为普通文件。路径互斥，父子域重叠时改列互斥的子目录或单文件。目录内已扫描的页面和显式文件按设备与文件号检查跨域别名，指向同一文件的符号链接、硬链接与大小写别名均会报错。未映射页面仍接受常规检查。
- `generated_blocks` 每项以 `source` 指向非 Markdown 文件域名，`page` 位于一个正文域内。`start` 和 `end` 各自精确匹配一整行，必须唯一、有序且各区间互斥。允许同源多页、同页多块。区间外正文由页面所属域维护，区间内只改源后重建。链接、占位符和预算仍覆盖全页。
- 在项目规则中记录生成命令、负责角色与新鲜度检查。检查器在 `scope` 中报告声明，核验来源文件存在及标记结构。数据格式、内容一致性、来源完备性与语义重复由项目工具和复核负责。保留原命令和退出码，将补充检查串入现有入口。独立验收基线由原责任方维护。

## 可选生命周期声明与校验

省略 `lifecycle`（或无配置文件）时完全不触发设计文档生命周期校验，兼容无配置与既有项目；配置可选 `lifecycle` 对象后，`check_docs.py` 将在 `scope.lifecycle` 与 `lifecycle.documents` 中输出可验证的处置结果：

- **复用既有项目配置与优先级**：项目 `AGENTS.md`、`docs/AGENTS.md` 与 `doc-rules.json` 优先于通用默认。`lifecycle` 支持通过 `"domain": "design"` 复用已声明的目录域，或通过 `"directory": "docs/design"` 直接指定目录（二者择一）；支持可选 `default_retention`（默认 `"retain"`，可选 `"retain"` / `"temporary"` / `"needs-verification"`）、自定义 `statuses` 与 `terminal_statuses`、`index_files`（默认 `["README.md", "index.md"]`，无声明时作为导航页跳过）及按路径覆写的 `rules`（每项含 `match` 与 `retention`，如将一次性临时目录声明为 `"temporary"`）。
- **文档级声明格式**：同时识别 YAML Frontmatter（`status` / `implementation_status` 与 `retention` / `retention_policy`）以及首个二级标题（`##`）前的顶部元信息列表（如 `` - **实现状态**：`implemented` ``、`` - **保留策略**：`retain` `` 或英文 `Status` / `Retention`，中文 `待核实` 等同 `needs-verification`）。
- **五类场景校验行为**：
  1. **已实现长期设计**（如 `status: implemented` + `retention: retain`，或仅标状态而继承默认 `retain`）：无告警、退出码 `0`，判定原位保留（`retain`）。
  2. **明确的一次性临时材料**（`retention: temporary`）：活跃期无告警；进入终态（默认 `implemented` / `superseded` / `deprecated`）时输出 `warning`（`lifecycle-cleanup-candidate`，退出码仍为 `0`），提示仅在有效信息有承接、引用已修复且获明确授权时方可清理。
  3. **未分类文档**（缺少实现状态或显式标为 `needs-verification` / `待核实`）：输出 `warning`（`lifecycle-unclassified`，退出码 `0`），判定原位保留并标待核实（`retain-needs-verification`），绝不推定删除。
  4. **冲突或非法声明**（文档内前后冲突、文档与项目 `rules` 冲突、多条 `rules` 互斥、或状态/保留策略取值非法）：输出 `error`（`lifecycle-conflict`，退出码 `1`），判定原位保留并标待核实直至冲突消除。
  5. **既有项目覆盖**：通过自定义域目录、`statuses` / `terminal_statuses`、`default_retention`、`index_files` 与 `rules` 覆盖默认规则后，检查器按项目配置校验。

从本 Skill 根目录运行以下最小样例，实际接入时沿用项目命令。

```sh
python3 - <<'PY'
from pathlib import Path
import subprocess, sys, tempfile

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for folder in ("design", "behavior", "status", "evidence", "decisions"):
        (root / "handbook" / folder).mkdir(parents=True)
        (root / "handbook" / folder / "index.md").write_text("# " + folder)
    (root / "handbook/design/core.md").write_text("# Core Design\n\n- **实现状态**：`implemented`\n- **保留策略**：`retain`\n")
    (root / "AGENTS.md").write_text("See [guide](handbook/index.md)")
    (root / "handbook/index.md").write_text("[Status](status/index.md)")
    (root / "handbook/plan.md").write_text("# Roadmap")
    (root / "data").mkdir()
    (root / "data/tasks.yaml").write_text("tasks: []")
    (root / "handbook/status/index.md").write_text("# Status\n<!-- tasks -->\nNone\n<!-- /tasks -->\n")
    rules = Path("assets/templates/doc-rules.json").resolve()
    subprocess.run([sys.executable, "scripts/check_docs.py", tmp, "--config", rules, "--json"], check=True)
PY
```

## 正式契约检查衔接

当项目包含正式契约时，应在本地检查入口及已有 CI 中串联对应工具链校验：
- **HTTP OpenAPI**：校验拆分 YAML 语法、外部 `$ref` 解析、`openapi.bundle.yaml` 新鲜度及路由/契约一致性（契约规范见独立 Skill `system-design`）。
- **Protobuf / GraphQL / JSON Schema / SQL**：复用项目既有的 `buf lint`、schema 编译器或迁移演练命令，区分静态契约通过与运行时集成通过。

## 检查边界与默认排除

- **已覆盖项**：必读文件存在性、显式文件篇幅预算、正文未填占位符（`{{...}}`、`待填写`、行首/冒号/括号/表格形式的 `TODO` 与 `TBD`，自动忽略代码块与普通散文讨论）、行内与引用式本地文件/图片链接存在性及越界拦截、已声明的文档域/生成区块结构，以及可选 `lifecycle` 声明解析与冲突/待核实检查。
- **未覆盖项**：不解析完整 CommonMark / MDX 扩展，**不校验 `#anchor` 标题锚点、外部 HTTP 链接、构建后站点路由或正文语义准确性**，这些需在审计或评审时单独核对。
- **默认跳过路径**：
  - 通用构建与依赖目录：`.git`、`.cache`、`node_modules`、`vendor`、`.venv`、`venv`、`__pycache__`、`dist`、`build`、`target`、`coverage`、`.generated`，以及任何符号链接/junction 目录。
  - 独立治理路径：`.agents/notes`（由外部 Notes 工具或独立规则校验），以及所有 `.<host>/skills` 项目级 Skill 安装目录（如 `.agents/skills`、`.claude/skills`、`.codex/skills`、`.cursor/skills`、`.gemini/skills`、`.github/skills`、`.opencode/skills`、`.windsurf/skills` 等，避免扫描第三方或本套件自带的 `assets/templates/` 触发占位符误报）。其他自定义生成目录可在 `exclude` 中显式声明（支持 `dir/**` 及通配符）。
- **退出码**：`0` 表示扫描范围内无错误；`1` 表示存在文档错误；`2` 表示配置非法或文件读取异常。

## 升级维护

日常检查直接运行目标项目内的 `scripts/check_docs.py`。后续升级脚本时，先对比项目内版本是否有合法定制，验证 `docs/doc-rules.json` 与退出码兼容后再更新。
