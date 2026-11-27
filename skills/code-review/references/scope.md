# 固定范围与版本

## 确认评审对象与只读查询

评审前先锁定项目根目录、目标快照与用户授权范围。代码注释或 PR 自述仅作背景线索，复现所用的配置、测试与生成产物均须与被审版本一致。

本地 Git 查询统一禁用可选锁与索引自动刷新，避免只读审查意外改写 `.git/index` 或触发外部 diff 转换器：

```sh
git --no-optional-locks -c diff.autoRefreshIndex=false status --short
git --no-optional-locks -c diff.autoRefreshIndex=false diff --no-ext-diff --no-textconv --cached
git --no-optional-locks -c diff.autoRefreshIndex=false diff --no-ext-diff --no-textconv
git --no-optional-locks -c diff.autoRefreshIndex=false ls-files --others --exclude-standard
```

读取 `git show` 等二进制或非 ASCII 输出时，按目标仓库真实文件编码（通常为 UTF-8）显式解码，避免因宿主机子进程默认编码不匹配而漏读源码。

## 本地多层改动辨析

- **三层边界**：暂存区是 `HEAD -> index`，未暂存是 `index -> 工作区`，新增未跟踪文件不出现在普通 `diff` 中。用户笼统要求“评审当前改动”时默认覆盖三层（排除构建产物与忽略目录）；用户指定只审暂存区时，必须通过 `git show :<path>` 读取暂存快照，不能直接读取被未暂存修改覆盖后的工作区文件。
- **交叉遮蔽提示**：若 `index` 存在回归而未暂存工作区恰好修复了它，评审最终工作区时可指出“单独部分提交 `index` 仍会引入回归”；只审 `index` 时，不能拿最终工作区的测试通过证明 `index` 无误。

## 提交与分支范围

```sh
git --no-optional-locks -c diff.autoRefreshIndex=false rev-parse <base>^{commit}
git --no-optional-locks -c diff.autoRefreshIndex=false rev-parse <head>^{commit}
git --no-optional-locks -c diff.autoRefreshIndex=false diff --no-ext-diff --no-textconv --find-renames <base-oid> <head-oid>
git --no-optional-locks -c diff.autoRefreshIndex=false show <head-oid>:<path>
```

- **区分端点对比与 `merge-base`**：用户指定两个具体提交做点对点对比时直接比较两端点；审查功能分支或 PR 的净引入变更时，默认以目标分支与 `head` 的 `merge-base` 作为补丁起点，并在报告中写明。
- **跨提交整体核对**：多提交范围须审查合成后的完整净差异（含重命名、文件权限、清单配置删除），并追踪同一 `head` 快照中未改动的上下游调用方，不能只看最后一个 commit。

## PR 与远端动态变化

- 通过可用工具查询 PR 真实目标分支、`base/head` OID 与状态，不硬编码默认主分支名称。读取远端信息不代表获准发布评论或合并。
- 审查结束前若远端可达，复核 `head` 或目标分支是否发生新推送或变基：若已变动，明确标注当前结论对应的 OID 快照并重核增量差异，不将旧快照结论直接套用于新提交。
