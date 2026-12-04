## Why

当前主窗口右侧边栏（`right_sidebar`）承载了缩略图、属性、描述（`description_dock`）、Flags（`flag_dock`）、标签（`label_dock`）、对象（`shape_dock`）以及文件搜索与文件列表（`file_dock`），这些面板均禁用了浮动与移动功能，无法拖出到第二屏幕；同时筛选功能（标签筛选、Group ID 筛选、反选）目前仅通过画布右键子菜单访问，底部状态栏（`MainWindow.statusBar()`）也占用主屏垂直空间。

在双屏标注场景下，用户希望最大限度释放主窗口作为纯标注画布的有效显示面积，同时在第二屏幕上集中使用筛选栏、右侧各功能面板与状态提示信息，且在不开启独立窗口时保持原主窗口功能、布局与交互零修改。

## What Changes

- 新增可独立弹出到第二屏幕的工具窗口（Companion Bar），采用**动态弹出 / 归还（Detach & Dock）**机制：
  - 关闭独立 Bar 时，主窗口与原实现 100% 一致，不改动原窗口默认行为与功能。
  - 打开独立 Bar 时，将整个右侧栏（缩略图、属性、描述、Flags、标签、对象、文件搜索行与文件列表）按原有显隐规则平滑迁入独立窗口，同时隐藏主窗口 `right_sidebar` 与底部 `statusBar()`，最大化主屏画布面积。
  - 关闭独立 Bar 时，将所有面板原样归还回主窗口右侧栏并恢复主窗口 `statusBar()`，不退出主程序。
- 在主界面顶部快捷栏（紧邻 `sidebar_toggle_button`）新增一键切换按钮，并在 `View` 菜单提供同步勾选入口。
- 在独立 Bar 顶部增加常驻筛选栏（标签下拉、Group ID 下拉、反选开关、一键清除），**保留画布右键筛选子菜单不变**，两者共享现有筛选状态机并实时双向同步。
- 独立 Bar 内部采用**嵌套 `QSplitter` 多列布局**（外层水平 `QSplitter` + 列内垂直 `QSplitter`），支持一键切换 `1 列` / `2 列`（`2×2` 默认左列描述+标签、右列对象+文件列表） / `3 列`（`2×3`），列宽与区块高度均可自由拖拽调节。
- 独立 Bar 底部镜像显示主窗口 `statusBar()` 的提示文本（暂不接管 `Popup` 气泡及历史消息日志）。
- 独立 Bar 支持**非输入态快捷键透传**：焦点不在文本输入类控件时，标注快捷键自动转发给主窗口/主画布执行。
- 通过现有 `QSettings` 持久化独立 Bar 的开关状态（重启自动打开）、多屏窗口位置与尺寸（副屏断开时自动回落主屏可用区域）、列数模式及各 `QSplitter` 分割比例。

## Capabilities

### New Capabilities

- `detached-companion-bar`：定义独立工具栏窗口的弹出/归还生命周期、顶部筛选栏双向同步、多列嵌套 `QSplitter` 布局、底部状态栏镜像、非输入态快捷键透传、顶部快捷栏触发入口及多屏持久化恢复行为。

### Modified Capabilities

无。

## Non-Goals

- 不修改主窗口未弹出状态下的右侧栏布局、外观、信号槽或默认行为。
- 不移除或改动画布右键菜单中的现有筛选子菜单。
- 不接管悬浮 `Popup` 气泡提示，也不新增提示历史日志面板。
- 不在独立 Bar 内部引入 `QDockWidget` 自由拖放拼图或 Tab 堆叠机制（采用嵌套 `QSplitter` 多列方案）。
- 不修改标注文件格式、导出格式或自动标注推理流程。

## Impact

- 计划新增模块：`anylabeling/views/labeling/widgets/companion_bar.py`（独立窗口、顶部筛选栏、嵌套 `QSplitter` 布局管理、状态栏镜像、快捷键透传与多屏几何校验）。
- 计划薄修改：`anylabeling/views/labeling/label_widget.py`（保存右侧栏子面板容器引用、添加顶部快捷栏按钮与 `View` 菜单入口、提供弹出/归还协调方法与筛选/状态栏同步钩子）及 `anylabeling/views/mainwindow.py`（主窗口关闭时保存并关闭独立 Bar）。
- 计划新增单测：`tests/test_widgets/test_companion_bar.py`。
- 配置存储复用既有隔离 `QSettings`（`self.settings`），不向 `.tmp/` 外写入测试配置，符合 `tests/conftest.py` 写保护约束。
