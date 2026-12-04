## Context

当前分支 `codex/4.2.1/rectangle-center-display` 已具备：
- 数据模型与校验：[rectangle_center_display.py](../../../anylabeling/views/labeling/rectangle_center_display.py)（`RectangleCenterPreferences`、`RectangleCenterDefinition`、`read_rectangle_center_preferences`）
- 渲染与命中：[rectangle_center_markers.py](../../../anylabeling/views/labeling/widgets/rectangle_center_markers.py)（`RectangleCenterMarkers`，复用 `keypoint_markers.py` 的 `draw_marker` 与 `_marker_geometry`）
- 菜单开关与配置提交：[label_widget.py](../../../anylabeling/views/labeling/label_widget.py)（`_commit_rectangle_center_preferences`、`apply_rectangle_center_display_config`）

本变更为上述能力补齐图形化配置管理与图例对照界面，整体交互与事务保存机制对齐 `KeypointDisplayDialog` 与 `KeypointLegend`。

## Goals / Non-Goals

- **Goals**:
  - 提供可视化配置管理弹窗，支持全局参数（`symbol_size`、`show_outline_on_hover_or_select`）与逐类别预设（`label`、`symbol`、`color`）的编辑、校验与原子保存。
  - 提供独立开关的图标图例面板，展示当前图像中出现的矩形类别及其实际渲染符号和颜色。
  - 保证配置保存失败时回滚界面状态且不破坏已保存配置，不修改任何标注数据。
- **Non-Goals**:
  - 不改变 `Shape` 或标注 JSON/YAML 文件结构。
  - 不在此变更中扩展 `rotation` 或多边形等非 `rectangle` 类型的中心图标显示。

## Decisions

1. **配置管理弹窗设计（`RectangleCenterDisplayDialog`）**
   - 参考 `KeypointDisplayDialog`，采用 `QDialog` + 顶部参数区（`symbol_size` 微调框、`show_outline_on_hover_or_select` 复选框）+ 中部表格（类别名输入、几何符号下拉框带实时图标预览、颜色选择/清空按钮）+ 底部增删行与确定/取消按钮。
   - **类别颜色留空语义**：若某行未设置自定义颜色（`color == ""`），渲染与预览默认跟随类别自身颜色；若设置 `#RRGGBB`/`#RRGGBBAA` 则优先使用自定义颜色。
   - **冲突与校验**：提交时调用 `read_rectangle_center_preferences` 校验类别名非空、无重复类别与合法颜色格式；失败时弹窗提示并保持编辑状态不关闭对话框；保存成功则通过 `_commit_rectangle_center_preferences` 原子写入用户配置并刷新画布与图例。
2. **图例面板设计（`RectangleCenterLegend`）**
   - 参考 `KeypointLegend`，使用紧凑的横向可滚动列表控件，挂载在画布区域下方（或与 `KeypointLegend` 同层位置），由 `View` 菜单独立勾选开关控制显隐（可在 `RectangleCenterPreferences` 增加 `legend: bool = False`，或由用户配置持久化）。
   - **图例条目生成**：在 `RectangleCenterMarkers` 中新增 `legend_entries(shapes)`，遍历当前画布上的普通矩形标注，按 `shape.label` 去重，提取每个类别当前实际使用的 `(label, symbol, color)`，按当前 `symbol_size` 渲染图标。
   - **刷新时机**：加载新图、增删/修改标注、切换图例开关或保存配置管理弹窗后自动刷新。
3. **配置字段兼容性**
   - 若在 `RectangleCenterPreferences` 中补充 `legend: bool = False` 字段，旧配置缺失该字段时由 `read_rectangle_center_preferences` 自动回退为 `False`，保持向后兼容。

## Risks / Trade-offs

- **与关键点图例同时开启时的布局空间**：图例面板采用紧凑单行水平布局，与 `KeypointLegend` 各自独立控制显隐，未开启时高度为 0，不占用画布空间。
- **跨类别颜色不一致**：同一类别在画布上通常共享同一 `line_color`；图例取该类别首个可见矩形的样式颜色（若有预设自定义颜色则优先用预设颜色）。
