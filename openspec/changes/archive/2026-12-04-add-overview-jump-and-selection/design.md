## Context

本变更是总体设计蓝图 [2026-12-03-info-filter-hub-and-overview-design.md](../../2026-12-03-info-filter-hub-and-overview-design.md) 的**批次 3（主线 B 交互闭环，覆盖第 5 轮 5C 全部交互细节）**，建立在批次 2（`upgrade-overview-multiview-filter`）提供的非模态窗口、`DatasetScanSnapshot` 内存快照与 `ShapeDetailsTableModel` 之上。

通过源码符号审查（`Canvas.select_shapes`、`LabelingWidget.shape_selection_changed`、`LabelingWidget._apply_shape_filter_visibility`），实施精准跳转选中必须妥善处理三处底层约束：
1. `Canvas.select_shapes(shapes)` 第 1 行会执行 `shapes = [shape for shape in shapes if not self.is_dimmed(shape)]`——若主窗口当前开启了 `FilterBar`（或批次 1 的 `stats_filter`）使目标框处于 `VISIBILITY_DIMMED` 或 `VISIBILITY_HIDDEN`，直接调用 `select_shapes` 会导致目标框被静默丢弃；
2. 若主画布当前处于绘制模式（`canvas.drawing()` 为 `True`），仅修改 `selected_shapes` 无法让用户直接按 `Delete` 或拖拽编辑目标框；
3. 非模态窗口存续期间，用户在画布删改保存对象后，旧快照中的 `shape_index` 会发生前移或失效，必须有严谨的三级匹配与失败保护。

## Goals / Non-Goals

### Goals
- 实现「图片统计」双击切图、「对象明细」双击单行切图并精准选中单个目标 `Shape`。
- 实现「对象明细」多选同图多行后通过「跳转并选中」按钮或 `Enter` 键一次性批量选中多个目标 `Shape`，并对跨图多选给出明确拦截提示。
- 保障跨图跳转前的 `may_continue()` 未保存保护、三级对象定位防误选、编辑模式切换与画布筛选退隐豁免。
- 实现「刷新当前图」单图增量缓存更新，免除每次单图修完后的全库重扫。
- 实现保持当前缩放比例不变前提下的视口外目标最小平移可见保障。

### Non-Goals
- 不支持上下方向键自动切图跳转。
- 不在跳转时自动放大或缩小画布缩放倍率。
- 不支持跨多张图片同时批量选中。

## Decisions

### 1. 三级对象定位算法与防误选熔断（`match_shapes_in_canvas`）
- **决策**：对每条待定位的 `ShapeScanRecord` 在目标图已加载的 `canvas.shapes` 中按以下顺序匹配（已匹配消耗的 `Shape` 在同一批次多选中不重复匹配）：
  1. **Tier 1（唯一 ID 精确匹配）**：若记录含非空 `shape_id`，在 `canvas.shapes` 中查找 `getattr(s, "xanylabeling_shape_id", None) == record.shape_id` 的首个未消耗对象；命中即返回（即使其标签或顶点刚刚被微调，唯一 ID 仍代表同一实体）。
  2. **Tier 2（原序号 + 签名校验）**：若记录无 `shape_id`（尚未跑过批量补 ID 的旧标注）且 `0 <= record.shape_index < len(canvas.shapes)`，检查 `s = canvas.shapes[record.shape_index]` 是否满足 `s.label == record.label and s.shape_type == record.shape_type and compute_points_signature(s.points) == record.points_signature`；一致则命中。
  3. **Tier 3（同图属性 + 几何容差唯一回退）**：若原序号因前面对象被删而偏移，在全图未消耗 `canvas.shapes` 中筛选 `s.label == record.label and s.shape_type == record.shape_type` 且顶点逐点最大偏差 `<= 1e-2` 像素的候选；若**恰好唯一命中 1 个**（或多选同坐标重复框按剩余未消耗顺序一一对应），返回该候选。
  4. **熔断保护**：单行跳转未命中时，清空当前画布选区并弹出非阻塞 `Popup` 提示：`目标对象已变更或已删除，请点击“刷新当前图”或“重新扫描”同步最新标注`；同图多选批量跳转时，若部分命中、部分已删，则选中全部成功命中的对象并提示已跳过 `K` 个已变更对象（若 `0` 个命中则同样清空选区并提示刷新），**绝不退回单纯按 `canvas.shapes[record.shape_index]` 盲选**。

### 2. 编辑态切换与画布筛选退隐豁免衔接
- **决策**：在 `LabelingWidget.jump_and_select_from_overview(image_path, target_records)` 中：
  1. 若 `os.path.normcase(os.path.abspath(image_path)) != os.path.normcase(os.path.abspath(self.filename or ""))`：先调用 `if not self.may_continue(): return False`；通过后调用 `self.load_file(image_path)` 并确认加载成功；
  2. 若 `self.canvas.drawing()` 为 `True`（当前在创建模式），调用 `self.toggle_draw_mode(edit=True)` 切回编辑模式；
  3. 执行三级匹配拿到 `matched_shapes`；
  4. **解除遮蔽保障**：对每个 `s in matched_shapes`，若 `s in self._manually_hidden_shapes` 则将其移出手动隐藏集合，若 `not self.label_info.get(s.label, {}).get("visible", True)` 或因当前 `FilterBar` / `stats_filter` 导致 `s` 处于 `VISIBILITY_HIDDEN` 或 `VISIBILITY_DIMMED`，确保 `s` 具有临时豁免（将 `s.xanylabeling_shape_id` 加入 `self._temp_exempt_shapes` 并重算一次 `_apply_shape_filter_visibility()`，若 `s` 尚无内存 `xanylabeling_shape_id` 则先赋予会话内 ID），从而使 `self.canvas.select_shapes(matched_shapes)` 100% 选中并高亮显示全部目标框！

### 3. 单行双击与同图多选批量选中的交互分工
- **决策**：
  - `ShapeDetailsTableView` 设置 `SelectionBehavior.SelectRows` 与 `SelectionMode.ExtendedSelection`；
  - **双击行**：只针对被双击的那 1 行执行单对象跳转选中；
  - **「跳转并选中」按钮 & `Enter/Return` 快捷键**：读取 `selectionModel().selectedRows()`（按代理视图行映射回源记录）：
    - 无选中行：按钮禁用；
    - 选中 `>= 1` 行且全部记录的规范化 `image_path` 相同：将该组 `target_records` 一次性传给 `jump_and_select_from_overview` 批量选中；
    - 选中多行但包含 `>= 2` 张不同图片：弹出提示 `批量选中仅支持同一张图片内的多个对象` 并保持当前状态不变。
  - 表格自身保留上下方向键焦点移动以供配合 Shift 多选，但**不连接** `currentRowChanged` 自动切图。

### 4. 保持缩放倍率下的视口外最小平移（`ensure_shapes_visible_without_zoom`）
- **决策**：
  - 同图跳转完全不触碰 `zoom_widget`；跨图跳转沿用 `load_file` 原有缩放策略（如用户开启了保持缩放比例则延续，未开启则适应窗口），**绝不额外根据目标框大小自动放大画布**；
  - 在 `select_shapes` 完成后，计算 `matched_shapes` 所有顶点的联合图像坐标包围盒 `union_rect`，乘当前画布 `scale` 并加上 `canvas.offset_to_center()` 转换为 `canvas` 控件像素矩形 `widget_rect`；
  - 读取 `scroll_area.viewport().rect()` 映射出的当前可见画布区域 `visible_rect`：
    - 若 `visible_rect.intersects(widget_rect)`（目标已在可见视野内，哪怕部分可见且中心或主体可读；更严格可要求包围盒中心或至少 25% 面积在视野内——取 **`not visible_rect.contains(widget_rect.center()) and not visible_rect.intersects(widget_rect)` 时平移，或统一当 `union_rect` 中心点不在 `visible_rect` 内且 `union_rect` 未完全包含 `visible_rect` 时调用 `scroll_area.ensureVisible(center_x, center_y, margin_x, margin_y)`**）：最稳妥无干扰的规则是——**仅当 `widget_rect` 与当前 `visible_rect` 无交集（完全在视野外），或交集过小（如中心点在视野外且超大框未覆盖视口）时，调用 `self.scroll_area.ensureVisible(...)` 执行最小滚动条平移（带 `48 px` 边距）**；若 `widget_rect` 已完整落在 `visible_rect` 内则滚动条纹丝不动！

### 5. 「刷新当前图」增量缓存替换（`replace_image_record`）
- **决策**：
  - 点击「刷新当前图」时：获取主窗口当前 `self.filename`；若当前图片不在总览快照的 `image_file_list` 中，提示「当前图片不在本次扫描列表范围内」；
  - 若当前画布处于脏状态（`self.dirty` 为 `True`，存在尚未保存的修改），优先询问/提示或直接基于当前画布内存 `self.canvas.shapes` 构建最新 `ImageScanRecord`（并在状态栏注明已同步当前画布状态；若无脏修改则重读磁盘对应 JSON，结果完全一致——直接统一：若 `not self.dirty` 走 `scan_single_image_file` 读盘以与磁盘源 100% 对齐；若 `self.dirty` 则弹出轻量提示「当前图片有未保存修改，请先保存后再刷新统计」或先调用保存，避免总览缓存混入未落盘的临时编辑而后用户放弃保存造成二次失真！**定为：若 `self.dirty` 则先走 `may_continue()` / 提示保存，保存或干净态下重读该单张图磁盘 JSON 调用 `snapshot.with_replaced_image(record)`**，与磁盘唯一真实源原则 100% 自洽！）。
  - 替换单张 `ImageScanRecord` 后，仅重算内存切片并刷新三个 `TableModel`，保留用户当前的激活页签、筛选条件、排序列与滚动位置。

## Risks / Trade-offs

- **风险 1：同图存在两个完全重合且同类别、同形状且均无 `shape_id` 的重复框时，多选两行可能两次命中第 1 个框**
  - *缓解*：匹配循环维护 `used_shape_ids: set[int]`（基于 Python `id(shape)` 对象标识去重），已命中的 `Shape` 实例不会在同一批批量选中里被第 2 条记录重复消费，从而确保两个重合重复框能被同时全部选中！
- **风险 2：将退隐目标加入 `_temp_exempt_shapes` 后下次切图残留**
  - *缓解*：`LabelingWidget` 现有的 `_temp_exempt_shapes` 在切图与清除筛选时本就会自动清空，生命周期天然吻合。
