# Design: add-detached-companion-bar

## 1. 架构决策与边界

### 1.1 单实例弹出 / 归还（Detach & Dock）
Qt 中同一 `QWidget` 实例只能归属于一个父容器。为实现“原窗口功能零修改且不引入双份状态同步风险”，采用单实例 reparent 托管模式：
- `LabelWidget` 构造右侧栏时，将各功能面板容器保存为稳定实例引用：
  - 辅助按需区：`thumbnail_container`、`attributes_container`（含 `shape_attributes` 与 `scroll_area`）、`flag_dock`
  - 核心四区块：`desc_panel`、`labels_panel`、`objects_panel`、`files_container`（含 `file_search_row` 与 `files_panel`）
- **弹出（Detach）**：
  1. 记录当前 `right_sidebar` 宽度与展开状态，暂停 `_update_ui_density` / `_remember_sidebar_width` 对 `right_sidebar` 的宽度覆盖。
  2. 解除各面板受 `right_sidebar` 限制的宽度约束，将各容器按当前列数模式放入 `CompanionBarWindow` 的嵌套 `QSplitter`。
  3. 隐藏主窗口 `right_sidebar` 与 `statusBar()`，将 `sidebar_splitter` 空间全部让给主画布。
- **归还（Re-attach）**：
  1. 将各面板容器按原顺序放回 `right_sidebar_layout`，恢复原 `right_sidebar` 宽度约束与显示状态。
  2. 恢复主窗口 `statusBar()` 显示。
  3. 更新顶部快捷栏按钮与 `View` 菜单的勾选状态。

### 1.2 顶部常驻筛选栏与右键菜单同源
- 现有筛选状态保存在 `LabelWidget`：`label_filter_combobox`、`gid_filter_combobox`、`_invert_shape_filter`（配合 `shape_filter.py`）。
- 画布右键菜单（`_append_filter_submenus`）保持原样不动。
- `CompanionBarWindow` 顶部 `FilterBar` 包含：
  - Label 下拉框（与 `label_filter_combobox.items` / `currentText()` 同步）
  - Group ID 下拉框（与 `gid_filter_combobox.items` / `currentText()` 同步）
  - 反选开关（与 `_invert_shape_filter` 双向绑定，无激活筛选时禁用，与右键行为一致）
  - 一键清除按钮（重置 label、gid 与反选状态；有激活筛选时高亮可点）
- 所有状态变更均通过 `LabelWidget` 既有方法（`set_label_filter_value`、`set_gid_filter_value`、`set_invert_shape_filter`）驱动，避免双份状态源分叉；`_refresh_shape_filters()` 与 `set_invert_shape_filter()` 执行后通知 `FilterBar` 刷新显示。

### 1.3 嵌套 `QSplitter` 多列布局（1 列 / 2 列 / 3 列）
独立窗口内容区采用外层水平 `QSplitter` + 每列一个垂直 `QSplitter`：
- **1 列（`1×N`）**：按原右侧栏顺序纵向排列（辅助按需区 → 描述 → 标签 → 对象 → 文件列表）。
- **2 列（`2×2` 默认分组）**：
  - 左列：辅助按需区（缩略图 / 属性 / Flags，无内容时保持隐藏）→ 描述 → 标签
  - 右列：对象 → 文件列表
- **3 列（`2×3`）**：
  - 第 1 列：辅助按需区（缩略图 / Flags / 属性）
  - 第 2 列：描述 → 标签
  - 第 3 列：对象 → 文件列表
- 各区块的显示/隐藏完全沿用主窗口原有手动控制与自动隐藏规则（如无缩略图/无属性/无 Flags 时隐藏，描述/标签/对象的勾选与 `View` 菜单显隐生效）。当某列内所有面板均隐藏时，该列自动隐藏或折叠，不留空白占位。
- 列间水平 `QSplitter` 可拖拽调节列宽，列内垂直 `QSplitter` 可拖拽调节区块高度；所有分割比例按列数模式分别持久化。

### 1.4 底部状态栏镜像
- `CompanionBarWindow` 底部内嵌 `QStatusBar`。
- 弹出时立即同步主窗口 `statusBar().currentMessage()`，并监听 `MainWindow.statusBar().messageChanged` 实时更新。
- 弹出期间隐藏主窗口 `statusBar()`，归还时恢复主窗口 `statusBar()` 显示。
- 不拦截或修改 `Popup` 浮动提示。

### 1.5 非输入态快捷键透传
- 在 `CompanionBarWindow` 上安装事件过滤器处理 `KeyPress`（以及 `ShortcutOverride` 如有必要）：
  - **放行本地编辑**：当 `QApplication.focusWidget()` 为文本输入/编辑控件（`QLineEdit`、`QTextEdit`、`QPlainTextEdit`、可编辑 `QComboBox`、`QAbstractSpinBox`）时，按键全部交由当前控件正常处理。
  - **保留列表自身导航**：当焦点在列表类控件（`QListWidget` / `QListView`）且按键为上下导航键或回车时，优先保留列表自身导航行为。
  - **透传标注快捷键**：其他情况下，若按键匹配主窗口已启用的 `QAction` 快捷键或画布快捷键，触发对应动作或将事件安全转发给主画布处理，减少双屏间来回点击主画布的焦点切换成本。

### 1.6 触发入口与多屏持久化
- **触发入口**：
  - 顶部快捷栏（`self.actions.tool` 尾部，紧邻 `self.sidebar_toggle_button`）新增 26×26 checkable `QToolButton`（`companion_bar_button`），视觉样式与现有 `sidebar_toggle_button` / `shortcuts_button` 一致。
  - `View` 菜单新增对应 checkable `QAction`，与顶部快捷栏按钮状态双向联动。
- **持久化键（写入现有 `self.settings`）**：
  - `companion_bar/open`：bool，上次关闭软件时是否处于弹出状态；启动完成且主窗口就绪后若为 `True` 则自动弹出。
  - `companion_bar/geometry`：`QByteArray`（`saveGeometry()`），记录跨屏坐标、尺寸与最大化状态。
  - `companion_bar/column_count`：int（`1` / `2` / `3`，默认 `2` 或 `1`，按约定支持自由切换并持久化）。
  - `companion_bar/splitter_state/<column_count>`：外层水平与各列垂直 `QSplitter` 的状态。
- **断副屏安全回落**：
  - 恢复 `geometry` 后检查窗口有效区域是否与 `QGuiApplication.screens()` 任意屏幕的 `availableGeometry()` 存在足够交集；若不在任何可见屏幕内（如第二屏已断开），自动居中/靠边回落到主屏可用区域。

### 1.7 生命周期与关闭语义
- 点击 `CompanionBarWindow` 的关闭按钮（`closeEvent`）：拦截默认销毁，执行“归还面板到主窗口 + 隐藏独立窗口 + 将 `companion_bar/open` 置为 `False`”，主程序继续运行。
- 关闭 `MainWindow`（`MainWindow.closeEvent`）：先保存当前 `companion_bar/open`（若当时处于打开态，保存为 `True` 以便下次启动自动打开）、窗口几何与分割比例，再安全关闭独立窗口并归还/清理资源，避免残留孤儿进程或退出卡死。

## 2. 风险与缓解
- **`label_widget.py` 超大文件改动风险**：将 90% 以上 UI 与交互逻辑封装在独立新文件 `companion_bar.py`，`label_widget.py` 仅做最小接入点。
- **宽/高约束与 `_update_ui_density` 冲突**：弹出态设置显式标志位（如 `_companion_bar_detached`），`_remember_sidebar_width` 与 `_update_ui_density` 在弹出态跳过对 `right_sidebar` 的宽度写回，归还时恢复原记录值。
- **Qt 离屏测试稳定性**：所有设置读写走 `self.settings`（已被 `tests/conftest.py` 重定向到 `.tmp/`），多屏回落逻辑支持在单屏/offscreen 环境下通过虚拟几何注入进行单元测试，不依赖真实双屏硬件即可覆盖核心分支。
