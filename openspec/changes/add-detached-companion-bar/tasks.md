# Tasks: add-detached-companion-bar

## 1. 独立窗口与多列布局基础
- [x] 1.1 新增 `anylabeling/views/labeling/widgets/companion_bar.py`，实现 `CompanionBarWindow` 顶层窗口、嵌套 `QSplitter`（外层水平 + 列内垂直）以及 `1 列` / `2 列`（`2×2`） / `3 列`（`2×3`）切换与空列自动收起。
- [x] 1.2 实现多屏几何持久化（`saveGeometry` / `restoreGeometry`）、列数与各 `QSplitter` 比例持久化，以及副屏断开时自动回落主屏可见区域的校验逻辑。

## 2. 顶部筛选栏与底部状态栏镜像
- [x] 2.1 在 `CompanionBarWindow` 顶部实现常驻 `FilterBar`（Label 下拉、Group ID 下拉、反选开关、一键清除与布局列数切换），并与 `LabelWidget` 现有筛选状态机双向同步。
- [x] 2.2 在 `CompanionBarWindow` 底部实现 `QStatusBar` 镜像，监听 `MainWindow.statusBar().messageChanged` 实时同步状态文本；确认不修改画布右键筛选菜单及 `Popup` 气泡行为。

## 3. 主窗口面板弹出 / 归还接入
- [x] 3.1 在 `anylabeling/views/labeling/label_widget.py` 保留右侧栏所有面板容器引用（缩略图、属性、Flags、描述、标签、对象、文件搜索与文件列表），不改变未弹出状态下的原外观与行为。
- [x] 3.2 在主界面顶部快捷栏（紧邻 `sidebar_toggle_button`）新增可勾选切换按钮，并在 `View` 菜单增加同步入口；实现 `detach_to_companion_bar` / `attach_from_companion_bar` / `toggle_companion_bar`。
- [x] 3.3 弹出时隐藏主窗口 `right_sidebar` 与底部 `statusBar()`，并保护 `_update_ui_density` / `_remember_sidebar_width` 不覆盖原右侧栏宽度；关闭独立窗口时归还所有面板并恢复主窗口状态。
- [x] 3.4 接入 `MainWindow.closeEvent` 与启动恢复流程：退出时保存打开态与布局，重启时若上次处于打开态则自动弹出并恢复副屏位置。

## 4. 非输入态快捷键透传
- [x] 4.1 在 `CompanionBarWindow` 实现非输入态快捷键事件过滤与透传：文本输入控件聚焦时不拦截，列表自身导航键保持原行为，其余标注快捷键转发至主窗口/主画布。

## 5. 验证与记录
- [x] 5.1 新增隔离 Qt 单测 `tests/test_widgets/test_companion_bar.py`，覆盖弹出/归还完整性、主窗口零破坏恢复、筛选双向同步、1/2/3 列切换与分割比例保存、底部状态栏镜像、非输入态快捷键透传及断副屏回落。
- [x] 5.2 按仓库规范运行定向测试、相关标注/画布回归、`black` / `flake8` 检查，并更新 `docs/custom_changes/`（CUSTOM-135）验证记录。
- [x] 5.3 在真实双屏环境完成人工验收（副屏拖拽、2×2/2×3 缩放、非输入态快捷键、重启自动恢复与断副屏回落）。
  - Windows 原生 Qt 已验证副屏放置、分隔条拖动、快捷键与重启布局恢复；2026-12-01 用户确认真实标题栏拖拽及物理断开副屏人工验收通过，且完成 Review 修复 4 项及 13 项定向测试复验。[验证报告](../../../reports/detached_companion_bar_20261201/REPORT.md)
