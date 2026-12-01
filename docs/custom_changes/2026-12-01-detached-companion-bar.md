# CUSTOM-135：独立工具栏窗口（双屏弹出/归还、多列布局与筛选栏）

- 状态：已验证（自动化回归 13 项、Review 修复复验与真实双屏人工验收均已通过）
- 功能分类：新增本地能力（兼对主窗口右侧栏与状态栏做薄接入）
- 创建日期、最后更新日期：2026-12-01（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1，功能分支 `codex/4.2.1/detached-companion-bar` 从 `1cb02b4a` 建立，实现起点 `31b67799`，集成目标为 `codex/4.2.1-baseline-organization`。
- 实现提交 / PR：本地实现，待推送与合入授权。
- 工作区已有修改、前置依赖：
  - 依赖当前 `codex/4.2.1-baseline-organization`（`1cb02b4a`）中 `label_widget.py` 的右侧栏结构与 `shape_filter.py` 筛选状态机。
  - 工作区开工时存在其他未提交文件（`.gitignore`、`AGENTS.md`、`docs/development/README.md`、`docs/development/understand-20261112/`、`reports/openspec_audit_20261117/`、`reports/static_audit_20261201.md`、`x-anyling长期开发任务.md`），均不属于本项，已保留未纳入本功能提交。

## 问题与目标

- **背景与痛点**：主窗口右侧边栏（缩略图、属性、Flags、描述、标签、对象、文件搜索与文件列表）及底部状态栏在双屏标注场景下占用大量主屏面积，且现有 `QDockWidget` 已禁用了浮动和移动能力，无法拖至第二屏幕；同时标签/Group ID 筛选目前只能通过画布右键子菜单操作，高频切换不便。
- **目标行为**：
  1. 在主界面顶部快捷栏（紧邻 `sidebar_toggle_button`）新增一键切换按钮（同步至 `View` 菜单）。
  2. 采用**动态弹出 / 归还（Detach & Dock）**模式：未弹出时主窗口与原功能 100% 一致；弹出时将整个右侧栏所有面板按原有显隐规则迁入独立顶层窗口，同时隐藏主窗口右侧栏与底部 `statusBar()`，最大化释放主画布面积；关闭独立窗口时无损归还回主窗口，不退出主程序。
  3. 独立窗口顶部新增常驻筛选栏（Label 下拉、Group ID 下拉、反选开关、一键清除），**保留画布右键筛选子菜单不变**，两者同源实时双向同步。
  4. 独立窗口内容区采用**嵌套 `QSplitter` 多列布局**（外层水平 + 列内垂直），支持一键切换 `1 列` / `2 列`（`2×2` 默认左列辅助区/描述/标签、右列对象/文件列表） / `3 列`（`2×3`），列宽与区块高度均可自由拖拽。
  5. 独立窗口底部镜像显示主窗口 `statusBar()` 提示文本。
  6. 独立窗口支持**非输入态快捷键透传**：焦点不在文本输入控件时，标注快捷键转发至主窗口/主画布。
  7. 通过 `QSettings` 记住开关状态（重启自动打开）、多屏窗口几何（副屏断开时自动回落主屏可见区）、列数模式及各 `QSplitter` 分割比例。
- **非目标范围**：
  - 不修改主窗口未弹出状态下的原界面布局、外观与功能逻辑。
  - 不移除或改动画布右键菜单中的现有筛选功能。
  - 不接管悬浮 `Popup` 气泡提示，也不新增历史消息面板。
  - 不采用 `QDockWidget` 自由拼图/Tab 堆叠方式（明确采用嵌套 `QSplitter` 多列布局）。

## 修改位置与方法

| 文件 | 实现 |
| --- | --- |
| `anylabeling/views/labeling/widgets/companion_bar.py` | 提供顶层窗口、两行常驻筛选栏、嵌套分隔条、状态栏镜像、快捷键路由与多屏几何校验。默认两列，各模式分别保存分隔条状态。 |
| `anylabeling/views/labeling/label_widget.py` | 顶部显示器按钮和 View 菜单共用一个勾选动作。弹出时迁移原面板实例，记录侧栏宽度和显隐，隐藏主窗口状态栏。归还时恢复原布局、对齐和显隐。顶部筛选栏调用现有筛选状态机。 |
| `anylabeling/views/mainwindow.py` | 主窗口首次显示后恢复上次的打开状态。正常退出通过关闭检查后，再保存布局并归还面板。 |
| `tests/test_widgets/test_companion_bar.py` | 使用隔离配置和真实 Qt 控件验证面板归还、筛选同步、列数与比例、状态消息、键盘焦点、重启保存和副屏缺失回落。 |

详细设计、需求规格与任务拆解见 OpenSpec 变更：[proposal.md](../../openspec/changes/add-detached-companion-bar/proposal.md) · [design.md](../../openspec/changes/add-detached-companion-bar/design.md) · [spec.md](../../openspec/changes/add-detached-companion-bar/specs/detached-companion-bar/spec.md) · [tasks.md](../../openspec/changes/add-detached-companion-bar/tasks.md)。

## 兼容与数据影响

- **标注文件格式**：无任何影响。
- **配置与持久化**：仅在现有 `QSettings`（`self.settings`）新增 `companion_bar/*` 命名空间键（开关状态、窗口几何、列数、各列 `QSplitter` 状态），不改动现有配置键。
- **快捷键与焦点**：文本输入控件聚焦时保持原有输入行为；列表控件保留上下导航；非输入态标注快捷键透传至主窗口/主画布，不新增冲突全局热键。
- **与其他定制功能关系**：保留画布右键筛选子菜单、右侧栏 HoverControl / 折叠勾选 / 可见与锁定按钮原行为不变。

## 验证

- 独立工具栏定向测试通过 13 项（含 Review 补充的 4 项边界回归），覆盖模拟副屏缺失回落、输出目录切换保持主状态栏隐藏、空 `screen()` 容错、`Esc` 冒泡至 `LabelingWidget` 与歧义快捷键不吞键、3 列隐藏列显隐分配宽度。测试使用 `.tmp/` 内独立配置和 INI 文件。
- 画布目录通过 770 项，相关标注、控件和文件列表已分批补跑。Black 通过，Flake8 新增/修改模块零告警（`label_widget.py` 的 8 条既有告警与起点一致）。CI 排除的工具栏布局与点云用例未运行。
- Windows 原生双屏联调通过副屏放置、分隔条和快捷键验证，新进程恢复到同一副屏及布局；2026-12-01 用户确认真实标题栏拖拽及物理断开副屏人工验收通过，OpenSpec 任务 5.3 已勾选（12/12）。[验证报告](../../reports/detached_companion_bar_20261201/REPORT.md)

## 迁移与回退

- 对本地实现提交执行 `git revert` 可归还到实施前状态。现有标注文件保持兼容，`companion_bar/*` 设置由本功能读取。

## 后续修订

| 日期 | 原因 | 实际改动 / 提交 | 验证结果 |
| --- | --- | --- | --- |
| 2026-12-01 | 完成功能讨论并按规范建工作分支、补齐 OpenSpec 方案与定制记录（不实施代码） | 新增 OpenSpec `add-detached-companion-bar`、CUSTOM-135 方案记录与仓库操作记录 | `openspec validate add-detached-companion-bar --strict` 通过；未实施代码 |
| 2026-12-01 | 按任务清单实施 | 新增独立窗口并接入标注主界面 | 定向测试 9 项通过，真实双屏人工验收待完成 |
| 2026-12-01 | Code Review 修复与人工验收收口 | 修复弹出态切换输出目录误显主状态栏、`save_layout` 空 `screen()` 判空、`Esc` 透传冒泡与歧义快捷键吞键、3 列隐藏列首次显示保底宽度，并补齐 4 项回归测试与 5.3 验收勾选 | 定向测试 13 项全绿，`black`/`flake8` 与 `openspec validate --strict` 通过；用户确认真实标题栏拖拽及物理断开副屏验收通过 |
