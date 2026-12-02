## Why

在画布或对象列表中选中对象（尤其是通过 `Ctrl + 左键` 框选、`Alt + 左键` 自由手绘多选、`Ctrl + A` 全选或列表多选同时选中多个目标）后，当前界面仅以高亮显示选区，缺少对“当前一共选中了多少个对象、每个类别各有多少个”的即时汇总。在密集标注与批量校验/批量改类场景中，用户需要一眼确认选区内各类别的数量分布，避免误选或漏选。

## What Changes

- **选中对象按类别统计与格式化（纯只读）**：
  - 只要当前选中对象数量 `>= 1` 即实时统计 `selected_shapes` 中各类别名称及数量；无选中或切图清空时自动隐藏。
  - 类别按**字母序**稳定排序（大小写不敏感主序、原字符次序）；空标签统一兜底显示为未命名标识。
  - 当选中类别数不超过 `N = 6` 时展示全部类别与计数；超过 `6` 类时展示前 `6` 类并追加 `… 等共 M 类` 省略提示。
  - 悬停 Tooltip 始终展示完整统计清单（总数 + 按字母序逐行列出全部类别及数量）。
- **双端状态栏永久区挂载与同步**：
  - 在主窗口底部状态栏永久区（`LabelingWidget.statusBar().addPermanentWidget(...)`）新增只读统计组件 `selection_stats_status`，与现有 `shape_filter_status` 并排，默认隐藏。
  - 在独立工具栏窗口 [`CompanionBarWindow`](../../../anylabeling/views/labeling/widgets/companion_bar.py) 底部 `status_bar` 永久区新增镜像只读统计组件及同步方法，在分离打开时立即同步当前统计，并在后续选区或标签变化时与主窗口保持一致。
- **全路径联动刷新**：
  - 除主入口 `shape_selection_changed` 外，在修改选中对象类别（`edit_label`、`_relabel_selection`、`batch_edit_labels`）、撤销/重做（`undo_shape_edit`、`redo_shape_edit`）、删除/复制/粘贴/合并选区及切图清空（`reset_state`）后同步刷新统计。
- **自动化验证**：
  - 补充纯统计/格式化单元测试及离屏主窗口 + Companion Bar 集成测试，覆盖空选、单选、多选、字母序排序、`N = 6` 截断与完整 Tooltip、改类/撤销重做联动及 Companion Bar 同步。

## Capabilities

### New Capabilities

- `selection-category-stats`：选中对象按类别实时只读统计能力，支持主窗口底部状态栏永久区与 Companion Bar 状态栏双端同步展示、字母序排序、最多展示 `6` 类截断与悬停完整 Tooltip。

### Modified Capabilities

- 无（不改变现有多选交互、筛选状态栏 `shape_filter_status`、Companion Bar 面板停靠行为，也不修改标注文件结构或用户配置格式）。

## Impact

- 涉及 `anylabeling/views/labeling/label_widget.py`（新增统计格式化辅助逻辑、主窗口状态栏永久区组件与各联动刷新入口）、`anylabeling/views/labeling/widgets/companion_bar.py`（新增独立窗口状态栏永久区统计组件与同步接口），以及 `tests/test_labeling/` 或 `tests/test_widgets/` 下的专项单测与集成测试。
- 仅新增纯只读 UI 状态显示，不新增持久化配置字段，不产生撤销记录或脏状态，不影响标注文件读写与导出格式。
