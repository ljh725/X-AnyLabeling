# Tasks: add-dense-visual-inspection

## 批次 1：底层命中权重重构与悬停预选中矩形边

- [x] 1.1 在 `anylabeling/views/labeling/widgets/rectangle_edge.py` 抽离单矩形无状态边判定辅助函数 `_rectangle_edge_hit_for_shape(shape, pos, *, include_handles=False)`，复用既有边界对称容差与小框向内 1/4 收缩逻辑，保持已选中单框 `CUSTOM-130` 路径不变。
- [x] 1.2 在 `anylabeling/views/labeling/widgets/canvas.py` 重构 `_shape_hit_candidates`：取消未选中框 Tier 0 顶点抢权；为未选中可交互矩形新增 Tier 1 边命中权重 `(1, edge_distance, area, -stack_index)`；确保小目标中心区保留至少 50% 内部命中区。
- [x] 1.3 在 `Canvas` 增加悬停预选中边临时状态 `_hover_rect_edge: tuple[Shape, str] | None` 与按压死区分流：悬停命中未选中矩形边时高亮对应边并切换调整光标；无修饰键左键 `< 3.5px` 单击选中、`≥ 3.5px` 且未锁定时无缝接管进 `EdgeDrag` 拖边（单次 Undo）；`Ctrl`/`Shift` 与 `locked` 保持原保护边界。
- [x] 1.4 补充并运行批次 1 隔离 Qt 单测（覆盖嵌套外框靠边优先、小框中心防吞没、悬停高亮边、轻点选中不脏历史、拖动直调单次 Undo 与 `CUSTOM-130` 既有回归），全量回归 `tests/test_canvas/`。

## 批次 2：多标签筛选、跨文件保持与视觉退隐态（Dimming）

- [x] 2.1 在 `anylabeling/views/labeling/shape_filter.py` 新增三态解析函数 `resolve_shape_display`（`visible` / `dimmed` / `hidden`）与多标签集合匹配，兼容保留既有 `desired_visibility` 函数与单测。
- [x] 2.2 在 `anylabeling/views/labeling/label_widget.py` 将筛选状态升级为独立于当前图的 `_active_label_filters: set[str]` 与 `_shape_filter_mode`（默认 `dim`），修复 `update_combo_box` 切图重置问题，实现缺失标签保留勾选 `(0)`、新建非筛选类框临时豁免、状态栏隐蔽计数提示及 `QSettings` 持久化。
- [x] 2.3 在 `anylabeling/views/labeling/widgets/companion_bar.py`（`FilterBar`）及主界面筛选入口接入多选标签芯片/勾选控件与“退隐 / 隐藏”切换，并与右键筛选菜单保持单一状态源双向同步。
- [x] 2.4 在 `Canvas` 与 `Shape.paint` 实现退隐态渲染（约 15%~20% 透明度细线、无填充、无标签、置于前景框下层）并在 `_shape_hit_candidates`、预选边与 `_finish_marquee_selection` 中实现退隐框点击穿透。
- [x] 2.5 补充并运行批次 2 隔离单测（`tests/test_labeling/test_shape_filter.py`、`tests/test_widgets/test_companion_bar.py` 及画布退隐穿透测试）。

## 批次 3：四角括号框与悬停聚光灯（含完全共线兜底轮切）

- [x] 3.1 在 `anylabeling/views/labeling/shape.py` 的 `Shape.paint` 为 `rectangle` 增加四角括号框渲染分支（仅未选中且非焦点矩形生效，角臂按 18% 边长与屏幕像素上下限钳制），并验证几何边命中不受视觉断边影响。
- [x] 3.2 在 `anylabeling/views/labeling/widgets/canvas.py` 实现悬停聚光灯模式（悬停高亮焦点框并退隐其余、移开即恢复、选中自动锁定焦点、仅焦点变化时重绘）及完全共线重叠时的 `Alt + 滚轮` / `Tab` 候选轮切与直接删除支持。
- [x] 3.3 在 `label_widget.py` 与 `companion_bar.py` 接入“四角括号框”和“悬停聚光灯”的 `View` 菜单、快捷入口与 `QSettings` 持久化，确保与既有“仅选中时显示标签”“隐藏背景图形”兼容。
- [x] 3.4 补充并运行批次 3 隔离 Qt 单测，运行 `black .`、`flake8` 与受影响测试全量回归，并结合两份真实案例（91 框围坐与 28 框 5 类课桌）完成人工视觉验收与 `CUSTOM-136` 记录收口。
  - 使用指定围坐图和课桌图的现有标注版本验收，分别为 92 框和 25 框（5 类）。通过 Qt 事件在实际主窗口操作并检查渲染截图。[批次 3 验证记录](../../../reports/dense_visual_inspection_20261201/REPORT.md#批次-3) · [真实样本验收](../../../reports/dense_visual_inspection_20261201/REPORT.md#两份真实样本视觉验收)
