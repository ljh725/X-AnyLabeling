# CUSTOM-135：独立工具栏窗口（双屏弹出/归还、多列布局与筛选栏）

- 状态：方案（仅完成讨论与方案/规格落盘，未进行代码实施）
- 功能分类：新增本地能力（兼对主窗口右侧栏与状态栏做薄接入）
- 创建日期、最后更新日期：2026-12-01（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1，工作分支 `codex/4.2.1/detached-companion-bar`，起点 `1cb02b4a`（来自本地集成分支 `codex/4.2.1-baseline-organization`）
- 实现提交 / PR：无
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

## 修改位置与方法（规划，尚未实施）

| 文件 / 函数 | 原行为 | 计划改后行为 | 迁移注意事项 |
| --- | --- | --- | --- |
| `anylabeling/views/labeling/widgets/companion_bar.py`（计划新增） | 无 | 提供 `CompanionBarWindow` 独立顶层窗口、顶部筛选栏、嵌套 `QSplitter` 1/2/3 列布局、底部 `QStatusBar` 镜像、非输入态快捷键透传与多屏回落校验 | 纯新增模块，与 `label_widget.py` 通过清晰回调/控制器接口解耦 |
| `anylabeling/views/labeling/label_widget.py`（计划薄修改） | 右侧栏固定在 `right_sidebar` 不可独立弹出；顶部快捷栏仅含右侧栏折叠按钮 | 保存右侧栏面板容器引用；顶部快捷栏新增可勾选切换按钮及 `View` 菜单同步项；新增 `detach_to_companion_bar` / `attach_from_companion_bar` / `toggle_companion_bar`；弹出期间暂停 `_update_ui_density` / `_remember_sidebar_width` 对 `right_sidebar` 的宽度写回；筛选刷新时同步通知顶部筛选栏 | `label_widget.py` 体积较大，仅做最小接入点，不重构既有右侧栏业务 |
| `anylabeling/views/mainwindow.py`（计划薄修改） | `closeEvent` 仅保存主窗口几何与状态 | 主窗口关闭前保存独立 Bar 的打开状态、几何与分割比例并安全关闭独立窗口；启动就绪后按记忆自动恢复 | 需遵守隔离配置测试约定，不绕过 `QSettings` 重定向 |
| `tests/test_widgets/test_companion_bar.py`（计划新增） | 无 | 覆盖弹出/归还完整性、筛选双向同步、1/2/3 列切换与比例持久化、底部状态栏镜像、非输入态快捷键透传、断副屏安全回落 | 遵循 `tests/conftest.py` 的 `QT_QPA_PLATFORM=offscreen` 与 `.tmp/` 写保护 |

详细设计、需求规格与任务拆解见 OpenSpec 变更：[proposal.md](../../openspec/changes/add-detached-companion-bar/proposal.md) · [design.md](../../openspec/changes/add-detached-companion-bar/design.md) · [spec.md](../../openspec/changes/add-detached-companion-bar/specs/detached-companion-bar/spec.md) · [tasks.md](../../openspec/changes/add-detached-companion-bar/tasks.md)。

## 兼容与数据影响

- **标注文件格式**：无任何影响。
- **配置与持久化**：仅在现有 `QSettings`（`self.settings`）新增 `companion_bar/*` 命名空间键（开关状态、窗口几何、列数、各列 `QSplitter` 状态），不改动现有配置键。
- **快捷键与焦点**：文本输入控件聚焦时保持原有输入行为；列表控件保留上下导航；非输入态标注快捷键透传至主窗口/主画布，不新增冲突全局热键。
- **与其他定制功能关系**：保留画布右键筛选子菜单、右侧栏 HoverControl / 折叠勾选 / 可见与锁定按钮原行为不变。

## 验证

- **方案阶段已执行验证**：
  - `openspec validate add-detached-companion-bar --strict`：通过（`Change 'add-detached-companion-bar' is valid`）。
- **代码实现与测试验证**：未实施，未运行产品测试与 `black`/`flake8` 检查（含被 CI 排除的 `test_toolbar_layout.py` 与 `test_pointcloud` 均未运行）。
- **计划验证**：
  - 实施后运行 `tests/test_widgets/test_companion_bar.py` 及相关 `tests/test_canvas/`、`tests/test_labeling/` 回归。
  - 在真实双屏环境完成人工验收（副屏拖拽、2×2 / 2×3 拖拽调尺寸、非输入态快捷键、重启自动打开与拔副屏回落）。

## 迁移与回退

- **回退步骤**：当前仅包含方案与台账文档，未修改业务代码；若取消本方案，直接回退本方案文档提交或删除 `openspec/changes/add-detached-companion-bar/` 及本条记录即可。
- **未来实施后回退**：业务实现集中于新增模块 `companion_bar.py` 与 `label_widget.py` / `mainwindow.py` 的少量接入点，支持按单功能提交 `git revert` 独立撤销。

## 后续修订

| 日期 | 原因 | 实际改动 / 提交 | 验证结果 |
| --- | --- | --- | --- |
| 2026-12-01 | 完成功能讨论并按规范建工作分支、补齐 OpenSpec 方案与定制记录（不实施代码） | 新增 OpenSpec `add-detached-companion-bar`、CUSTOM-135 方案记录与仓库操作记录 | `openspec validate add-detached-companion-bar --strict` 通过；未实施代码 |
