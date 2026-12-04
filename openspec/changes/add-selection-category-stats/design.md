## Context

当前标注主界面中：
- 画布多选（点选、`Ctrl + 左键` 框选、`Alt + 左键` 自由手绘多选、`Ctrl + A` 全选、同类别循环选中）与右侧对象列表（`label_list`）多选，最终都会统一汇入 [`LabelingWidget.shape_selection_changed`](../../../anylabeling/views/labeling/label_widget.py) 并更新 `self.canvas.selected_shapes`。
- 主窗口底部状态栏已通过 `self.statusBar().addPermanentWidget(self.shape_filter_status)` 挂载筛选统计标签，默认隐藏、仅在有筛选结果时显示。
- 独立工具栏 [`CompanionBarWindow`](../../../anylabeling/views/labeling/widgets/companion_bar.py) 自带独立的 `self.status_bar = QtWidgets.QStatusBar()`，在 `detach_to_companion_bar()` 分离侧边栏时会隐藏主窗口状态栏（`self.statusBar().hide()`），仅转发 `statusBar().messageChanged` 临时消息，目前未镜像永久区统计组件。

本变更在现有状态栏机制上新增一套轻量的“选中对象按类别统计”纯只读显示，同时覆盖主窗口状态栏与 Companion Bar 状态栏。

## Goals / Non-Goals

- **Goals**:
  - 只要存在选中对象（`len(selected_shapes) >= 1`），立即按类别显示当前选中总数及各类别数量；清空选区或切图后自动隐藏。
  - 类别按字母序稳定排列，超过截断阈值 `N = 6` 时截断显示前 6 类并标明总类别数，同时通过悬停 Tooltip 提供完整清单。
  - 在主窗口底部状态栏永久区与 Companion Bar 底部状态栏永久区双端一致展示，打开/关闭 Companion Bar 时状态无缝衔接。
  - 在选区不变但类别或对象发生变更（改类、批量改类、撤销/重做、删除/合并、切图重置）时保持统计实时准确，不引入额外脏状态或撤销记录。
- **Non-Goals**:
  - 不提供点击统计项反选/过滤等交互操作（严格纯只读）。
  - 不在右侧 `Objects` 面板或画布浮层重复展示该统计。
  - 不新增用户配置项或持久化设置。

## Decisions

1. **独立纯函数负责汇总与文本生成**
   - 将统计与格式化抽为无 Qt 依赖（或仅接收翻译文本模板）的纯辅助函数，便于单元测试和复用：
     - 输入：`selected_shapes`、截断阈值 `max_categories = 6`、未命名兜底文案。
     - 统计口径：按 `shape.label` 分组计数；若 `shape.label` 为 `None` 或去除空白后为空，归入未命名标签（如 `"(Unlabeled)"` / `self.tr("(Unlabeled)")`）。
     - 排序规则：`sorted(counts.items(), key=lambda item: (item[0].casefold(), item[0]))`，实现大小写不敏感字母序，同名大小写差异时保持稳定确定性。
   - 输出 `(summary_text, tooltip_text)`：
     - 空选区返回 `("", "")`。
     - 未超过 `6` 类：`Selected {total}: {label1}: {c1}, {label2}: {c2}, ...`（经 `self.tr(...)` 本地化）。
     - 超过 `6` 类：展示前 6 个类别，后接 `... ({n_categories} classes total)` / `… 等共 {n_categories} 类`。
     - Tooltip：首行显示总数与类别数，随后按字母序逐行列出全部 `{label}: {count}`，不受 `N = 6` 截断限制。

2. **主窗口与 Companion Bar 双端状态栏永久区同步**
   - 在 `LabelingWidget.__init__` 中紧邻 `self.shape_filter_status` 创建 `self.selection_stats_status = QLabel()`，挂入 `self.statusBar().addPermanentWidget(self.selection_stats_status)`，初始 `hide()`。
   - 在 `CompanionBarWindow.__init__` 中创建只读 `self.selection_stats_status = QLabel()`，挂入 `self.status_bar.addPermanentWidget(self.selection_stats_status)`，初始 `hide()`；对外提供 `set_selection_stats(text: str, tooltip: str)` 方法统一更新文本、Tooltip 与可见性。
   - 在 `LabelingWidget` 中新增统一刷新方法 `_update_selection_stats(self, selected_shapes=None)`：
     - 读取当前 `selected_shapes`（缺省取 `self.canvas.selected_shapes`），计算 `(text, tooltip)`；
     - 同步更新 `self.selection_stats_status`；
     - 若 `self._companion_bar is not None`，调用 `self._companion_bar.set_selection_stats(text, tooltip)`。
   - 在 `detach_to_companion_bar()` 创建 `self._companion_bar` 后立即调用一次 `_update_selection_stats()`，保证带着已有选区打开 Companion Bar 时立即可见。

3. **全路径刷新挂接点**
   - `shape_selection_changed`：所有画布/列表选区变化的主入口，直接调用 `_update_selection_stats(self.canvas.selected_shapes)`（包括画笔模式下选区被强制回正的分支）。
   - 改类入口：`edit_label`、`_relabel_selection`、`batch_edit_labels`（以及数字快捷键改类路径）在完成 `shape.label` 更新后调用 `_update_selection_stats()`。
   - 撤销/重做入口：`undo_shape_edit`、`redo_shape_edit` 重载快照后刷新统计。已选对象的类别发生变化时，按稳定的 `xanylabeling_shape_id` 重选仍可见的对象，通过选区信号刷新两端。
   - 清空/切图入口：`reset_state` 在清空对象列表前取消画布选区，并调用 `_update_selection_stats([])` 清空统计。

4. **长文本与窄窗口防撑宽处理**
   - 状态栏永久区 `QLabel` 仅展示简洁摘要（受 `N = 6` 截断限制），并设置清晰的 `setToolTip(tooltip)`；不设强制最小宽度以防挤压主窗口或 Companion Bar 窗口缩放。

## Risks / Trade-offs

- **Companion Bar 已镜像状态栏的既有测试兼容性**：`CompanionBarWindow` 仅在有选中对象时显示 `selection_stats_status`，未选中时保持隐藏，不影响既有 Companion Bar 布局与状态消息转发测试。
- **局部改类路径遗漏**：标注代码中修改 `shape.label` 的入口不止一处（编辑对话框、数字快捷键批量改类、批量标签编辑、撤销/重做等），实施时需逐一核对调用链并补充集成测试覆盖。
- **超长单个类别名称**：即使类别数 `<= 6`，若用户使用极长类别名，状态栏仍可能较宽；当前保持原名完整显示以便辨识，并在 Tooltip 中提供逐行完整列表，后续如有反馈再考虑单类别名省略策略。
