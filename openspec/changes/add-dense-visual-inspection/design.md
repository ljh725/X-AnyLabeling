## Context

本变更面向多目标高密遮挡与多类别并存的矩形标注复核场景，目标是在原生主画布和既有独立工具栏（`CUSTOM-135`）之上，通过**命中交互层**与**视觉信息层**协同改造，降低视觉辨识难度与重叠区误选/误删成本。

当前代码基线（`codex/4.2.1/detached-companion-bar` @ `25713ec6`）关键现状：
- `anylabeling/views/labeling/widgets/canvas.py`：`_shape_hit_candidates` 将所有对象的顶点放进 Tier 0（未区分是否已选中），且 `rectangle` 不满足 `can_add_point()` 而缺少 Tier 1 边权重，直接掉入 Tier 2 按面积排序。
- `anylabeling/views/labeling/widgets/rectangle_edge.py`：`RectangleEdgeMixin` 已实现成熟的四边几何距离、图像边界对称容差、小框向内收缩 1/4 带宽、中点把手与 `EdgeDrag` 偏移保真拖动，但 `_rectangle_edge_hit` 入口硬编码仅查单个已选中矩形 `self._point_fit_selected_rectangle()`。
- `anylabeling/views/labeling/shape_filter.py`：已实现纯函数规则，但仅支持单个 `label: str`，返回二态 `bool`；`label_widget.py` 的 `update_combo_box` 在切图发现新图缺少当前标签时会将筛选重置为 `""`。
- `anylabeling/views/labeling/shape.py`：`Shape.paint` 对 `rectangle` 固定绘制完整闭合四边。

## Goals / Non-Goals

### Goals
1. **无新底层对象**：矩形边预选与高亮完全基于原生 4 点 `Shape` 与临时交互态 `(shape, edge)` 实现，JSON 与 `Shape` 模型零变化。
2. **命中治本**：未选中框不抢顶点权重；未选中矩形支持 Tier 1 边命中并按小框规则保护中心区；悬停预选边支持单击选中与拖动直调无缝分流。
3. **上下文不丢失的筛选**：支持多标签集合筛选、跨文件保持与三态视觉退隐（`visible` / `dimmed` / `hidden`），退隐框点击穿透。
4. **视觉线条大幅减负**：未选中矩形支持四角括号渲染，叠加悬停聚光灯与完全共线兜底轮切，鼠标指哪哪清晰。
5. **按 3 个独立批次增量交付**：每批次均可单独运行自动化回归与人工验收，风险可控。

### Non-Goals
- 不对非矩形（polygon / rotation / cuboid / point / linestrip）引入四角括号或预选边直拖，保持其原有交互。
- 不修改现有 `CUSTOM-130` 在已唯一选中矩形上的中点把手与优先拖边规则。
- 不修改测试配置隔离守卫，所有新增设置键复用既有 `QSettings`（`self.settings`）或配置模块。

## Decisions

### 1. 批次 1：`_shape_hit_candidates` 分层与预选边判定复用
- **几何判定抽取**：从 `RectangleEdgeMixin._rectangle_edge_hit(pos)` 抽离无状态辅助方法 `_rectangle_edge_hit_for_shape(shape, pos, *, include_handles=False) -> tuple[float, str] | None`，返回 `(distance, edge)`。
  - 已选中单框继续走原有 `CUSTOM-130` 路径（`include_handles=True`，Tier 0 最高优先级）。
  - 未选中矩形在 `_shape_hit_candidates` 中调用 `_rectangle_edge_hit_for_shape(shape, pos, include_handles=False)`，命中则以 `(1, edge_distance, area, -stack_index)` 纳入 Tier 1。
- **取消未选中框 Tier 0 顶点抢权**：在 `_shape_hit_candidates` 中，仅当 `shape.selected`（或点/线类本身无内部面积的几何类型保持原有逻辑）时才允许进入 Tier 0 顶点命中；未选中矩形不再因角点 `epsilon` 抢走悬停或吞没小目标中心。
- **小目标中心保护**：沿用 `rectangle_edge.py` 已有阈值 `small = min(w, h) * scale < 3 * epsilon`，向内边带宽不超过 `span / 4`，保证小目标中心至少保留 50% 内部命中区（Tier 2）。
- **悬停预选边状态与单击/直拖分流**：
  - 在 `Canvas` 上增加临时状态 `_hover_rect_edge: tuple[Shape, str] | None` 与待定按压态 `_pending_hover_edge: tuple[Shape, str, QPointF] | None`。
  - `mouseMoveEvent` 悬停更新时，若最高优先级候选来自未选中矩形的 Tier 1 边命中，则记录 `_hover_rect_edge = (shape, edge)`，设置对应 `SizeHorCursor` / `SizeVerCursor`，并在 `paintEvent` 中沿该框对应边叠画一条高对比强调线。
  - 无修饰键左键按下且存在 `_hover_rect_edge` 时，仅记录按压起点 `_pending_hover_edge`，暂不立即修改坐标：
    - 若在移动距离 `< 3.5px`（屏幕像素）内松开：执行普通单选 `select_shapes([shape])`，不产生 Undo 记录；
    - 若按住移动距离 `≥ 3.5px` 且 `not shape.locked`：先选中 `shape`，随后用原始按压点构造 `EdgeDrag` 无缝接管进现有 `_rectangle_edge_move` 流程，释放时提交单次 Undo。
  - 若按下时携带 `Ctrl` / `Shift` 修饰键或处于绘制模式，跳过预选边分流，严格走既有框选 / 单点拟合 / 绘制逻辑。

### 2. 批次 2：三态 `shape_filter`、跨文件保持与退隐渲染
- **纯规则层扩展（`shape_filter.py`）**：
  - 定义三态常量 `VISIBILITY_VISIBLE = "visible"`、`VISIBILITY_DIMMED = "dimmed"`、`VISIBILITY_HIDDEN = "hidden"`，及过滤模式 `FILTER_MODE_DIM = "dim"`（默认）、`FILTER_MODE_HIDE = "hide"`。
  - 兼容保留原有 `desired_visibility(...) -> bool` 签名（供既有调用和单测零破坏），新增 `resolve_shape_display(shape, labels=(), gid=NO_GROUP_FILTER, label_visible=True, invert=False, manually_hidden=False, filter_mode=FILTER_MODE_DIM, temp_exempt=False) -> str`：
    1. `manually_hidden` 或 `not label_visible` → 始终返回 `hidden`；
    2. 未激活筛选或 `temp_exempt=True` → 返回 `visible`；
    3. 匹配筛选结果（含 `invert` 翻转）为真 → `visible`；为假 → 若 `filter_mode == "dim"` 返回 `dimmed`，否则 `hidden`。
- **跨文件保持与候选项合并**：
  - `LabelingWidget` 维护独立于当前图的 `self._active_label_filters: set[str]`、`self._shape_filter_mode: str`（`dim` / `hide`）及 `self._persist_label_filter_across_files: bool`（默认 `True`）。
  - 切图执行 `update_combo_box` / 刷新筛选栏时，不再因为当前图不含某已选标签而清空 `_active_label_filters`；筛选控件展示 `当前图标签 ∪ 已选但当前图缺失的标签（显示计数 0 且保持勾选）`，并同步到 `companion_bar.FilterBar` 与右键菜单。
  - 当筛选激活且用户新绘制了一个不在筛选集内的框时，将其加入当前图临时豁免集 `_temp_exempt_shapes`（切图清空），并在状态栏给出轻提示，避免“画完即消失/退隐”。
- **退隐态渲染与穿透**：
  - `Canvas` 增加 `self.dimmed_shapes: set[Shape]`（或辅助查询 `is_dimmed(shape)`）。
  - `dimmed` 框在 `_shape_hit_candidates`、`_finish_marquee_selection` 与悬停预选边中**直接跳过**（与 `not is_visible(shape)` 同等不可交互）。
  - `paintEvent` / `Shape.paint` 对 `dimmed` 框使用低存在感样式：固定约 18% 不透明度细线（alpha ≈ 46）、关闭填充色、关闭顶点圆点、关闭标签文本；绘制顺序置于正常可见框之下，确保不遮挡前景高亮框。

### 3. 批次 3：四角括号框与悬停聚光灯

> 四角括号框已由 [retire-corner-brackets](../retire-corner-brackets/proposal.md) 退役，以下保留批次 3 的原始设计。

- **四角括号框（`Shape.paint`）**：
  - 仅在 `corner_brackets_mode=True`、且 `shape.shape_type == "rectangle"`、且非选中、非悬停焦点、非编辑草稿时生效。
  - 4 个 L 形角臂长度按 `arm_x = clamp(w * 0.18, min_px / scale, max_px / scale)`、`arm_y = clamp(h * 0.18, min_px / scale, max_px / scale)` 计算（其中 `min_px = 6`、`max_px = 28`，且不超过对应边长的 `0.42` 防止极小框两角粘连成整线）。
  - 仅绘制 4 个角路径，不改 `shape.make_path()` 与 `shape.bounding_rect()`，因此 Tier 1 几何边命中与框内命中天然不受视觉断边影响。
- **悬停聚光灯（`Canvas`）**：
  - 新增开关 `hover_spotlight_enabled: bool`（持久化至 `QSettings`）。
  - **动态焦点解析**：
    - 若存在已选中框（`selected_shapes` 非空）：聚光灯锁定在 `selected_shapes`，其余未选中可见框自动进入临时聚光灯退隐态（点击穿透或仅在点击空白/切对象时解除，保持调边零干扰）。
    - 若无选中框且鼠标悬停命中有效候选框（`h_shape` 非空）：聚光灯聚焦于当前焦点框（完整实线 + 标签），其余非焦点框进入临时聚光灯退隐态；鼠标移至空白处立即恢复。
  - **完全共线/同像素重叠兜底轮切**：
    - `Canvas` 在光标移动距离超过小阈值（如 4px）时重置轮切偏移 `_overlap_cycle_index = 0`；
    - 当 `hover_spotlight_enabled` 开启且光标处 `_shape_hit_candidates(pos)` 候选数 ≥ 2 时，支持 `Alt + 滚轮`（无其他冲突动作时）或 `Tab` 在候选列表中循环递增/递减 `_overlap_cycle_index`，实时切换焦点框并在状态栏显示 `重叠聚焦 2/4: <label>`，支持直接按 `Delete` 删除当前焦点框或单击锁定选中。

## Risks / Trade-offs

- **风险 1：`canvas.py` 渲染与事件路径耦合度高，可能影响既有 770+ 画布单测**
  - *缓解*：所有新视觉特性（四角括号、悬停聚光灯、视觉退隐模式）均有清晰开关和默认值边界；批次 1 改动完成后立即全跑 `tests/test_canvas/` 确认零回归，再进入批次 2/3。
- **风险 2：悬停聚光灯导致 `mouseMoveEvent` 高频重绘，在 90+ 框高密图上出现帧率抖动**
  - *缓解*：仅当焦点框 `id(focus_shape)` 或 `_hover_rect_edge` 实际变化时才触发 `self.update()`，避免光标在同框内微动导致冗余全画布重绘。
- **风险 3：`FilterBar` 在主窗口未弹出与独立工具栏弹出两种形态下同步遗漏**
  - *缓解*：所有多选筛选与退隐/隐藏状态收口在 `LabelingWidget` 单一状态源，独立工具栏 `FilterBar` 与主界面右键菜单仅作为视图订阅方同步刷新。

## Open Questions

- 批次 3 的悬停聚光灯在“已选中框锁定聚焦”时，用户是否希望**单点其他空白处取消选中恢复全览**即可，还是也需要额外快捷键（例如 `Esc` 已天然取消选中）？默认复用点击空白与 `Esc` 即可。
- 重叠兜底轮切是否同时开放 `Alt + 滚轮` 与 `Tab`（默认两者均支持，非聚光灯/非重叠态下不改变原行为）。
