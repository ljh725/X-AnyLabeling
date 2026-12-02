## Context

当前工作分支 `codex/4.2.1/alt-freehand-selection` 基于 `codex/4.2.1/rectangle-center-display`（起点提交 `944fd1a7`）切出，已具备：
- 矩形中心点类别图标显示：`Canvas.rectangle_center_markers`（[rectangle_center_markers.py](../../../anylabeling/views/labeling/widgets/rectangle_center_markers.py)），通过全局开关 `preferences.enabled` 控制所有普通矩形（`rectangle`）是否以中心图标渲染，并通过 `rectangle_center(shape)` 计算矩形中心点。
- `Ctrl + 左键` 矩形框选（CUSTOM-117）：[canvas.py](../../../anylabeling/views/labeling/widgets/canvas.py) 中的 `_marquee_*` 状态与 `_finish_marquee_selection` 实现了编辑模式下的追加多选、可见性与退隐过滤以及完整取消保护。
- 既有 `Alt` 绑定：
  - 编辑模式下 `ev.modifiers() == Qt.AltModifier and self.can_erase_selected_vertices()` 触发多边形/折线顶点橡皮擦。
  - 绘制模式下 `Alt + 左键` 触发画布平移（`_is_pan_gesture`）。

本变更在 `Canvas` 中增加一套独立的自由手绘多选状态机，与 `_marquee_*` 及顶点橡皮擦保持清晰边界。

## Goals / Non-Goals

- **Goals**:
  - 在编辑模式下通过 `Alt + 左键` 拖拽实现低摩擦的自由手绘多选矩形。
  - 依据 `rectangle_center_markers.preferences.enabled` 自动切换判定语义：开启时为“闭合套索包含中心点”，关闭时为“自由划线与矩形重叠”。
  - 中心图标模式下提供顺滑绘制手感、起点吸附闭环提示与 `WindingFill` 非零环绕容错，且严格要求松手时处于吸附闭环状态才执行选中。
  - 保证中途松开 `Alt`、按 `Esc`、窗口失焦、切图或切换模式时立即干净取消，不污染选区、撤销栈或脏状态，并在 Windows 上避免 `Alt` 误触发菜单栏焦点。
- **Non-Goals**:
  - 不在此变更中支持 `rotation`、`polygon`、`point`、`line`/`linestrip` 等非 `rectangle` 类型的自由手绘多选。
  - 不改变 `Ctrl + 左键` 矩形框选行为，不替换多边形/折线顶点橡皮擦。
  - 不新增标注文件字段或持久配置项。

## Decisions

1. **快捷键入口与优先级（`Alt + 左键`）**
   - 仅在 `self.editing()`、非画笔模式（`not self.is_brush_mode`）、`ev.button() == LeftButton`、`ev.modifiers() == AltModifier`、且 `not self.can_erase_selected_vertices()` 时进入自由手绘多选按下预备态。
   - 不区分左右 `Alt`；当本手势激活或捕获了 `Alt` 时，在 `mousePressEvent` / `mouseReleaseEvent` / `keyReleaseEvent` 中调用 `ev.accept()`，防止 Windows 平台释放 `Alt` 键后焦点跳转到主窗口菜单栏。
   - 仅轻点 `Alt + 左键`（移动距离小于 `QApplication.startDragDistance()`）直接清理状态并忽略，不产生意外选择或拖动。

2. **独立状态机与采点策略**
   - 在 `Canvas` 中维护独立状态字段（如 `_freehand_points`、`_freehand_press_pos`、`_freehand_dragging`、`_freehand_closed`、`_freehand_left_start_zone`、`_freehand_cancelled`、`_freehand_center_mode`），与 `_marquee_*` 互不复用。
   - 按下时锁存本次手势的模式快照（`self.rectangle_center_markers.preferences.enabled`）。
   - 拖动启动后，按最小屏幕采样步长（如 `3–4px` 换算为逻辑坐标）追加轨迹点，既保证手绘曲线顺滑，又避免高刷新率鼠标产生过多冗余点影响命中计算与重绘。

3. **中心图标模式：起点吸附闭环与 `WindingFill` 包含判定**
   - 定义屏幕空间吸附半径（如 `14px`，换算为逻辑半径 `14.0 / self.scale`）。
   - 只有当轨迹点数 `>= 3` 且鼠标曾离开起点吸附区（`_freehand_left_start_zone == True`）后，鼠标再次进入起点吸附半径内时，置 `_freehand_closed = True`；若鼠标移出吸附半径则恢复 `_freehand_closed = False`。
   - 绘制预览：
     - 未闭环：绘制自由折线 + 起点淡色吸附参考圆环。
     - 已闭环：起点圆环高亮 + 自动首尾闭合轨迹并填充半透明颜色预览选区。
   - 松手结算：
     - 若 `_freehand_closed` 为 `False`，直接取消，不选中任何对象。
     - 若 `_freehand_closed` 为 `True`，用 `_freehand_points` 构造闭合 `QPainterPath` 并显式设置 `path.setFillRule(Qt.FillRule.WindingFill)`，对每个候选矩形判断 `path.contains(rectangle_center(shape))`。

4. **原生矩形框模式：自由划线重叠判定**
   - 不启用闭环吸附，不绘制闭合填充，仅绘制自由折线轨迹预览。
   - 松手结算：对每个候选矩形构造其规范化 `QRectF`（由 `shape.points` 外接矩形得到），判断自由折线是否与该矩形发生重叠：
     - 任意采样点落在矩形内（含边界），或
     - 任意相邻两点构成的线段与矩形四条边之一相交（或穿过矩形内部）。
   - 只要满足上述条件即判定命中；即使轨迹画成大圈将矩形完整围在中间、但线条本身未触碰矩形，也不选中。

5. **候选对象过滤与追加选中**
   - 沿用现有 `_finish_marquee_selection` 的可见性与退隐过滤约束，并额外限制 `shape.shape_type == "rectangle"`：
     - `shape.visible`、`self.is_visible(shape)`、非退隐/非聚光灯隐藏状态、且 `shape.points` 有效。
     - 允许选中锁定标注（`shape.locked` 不拦截选择，保持原有锁定操作限制）。
   - 将命中矩形按画布顺序**追加**到当前 `self.selected_shapes`（去重）后调用 `self.select_shapes(selected)`。

6. **全路径取消保护**
   - 在 `keyReleaseEvent` 中监听 `Key_Alt`（`not ev.isAutoRepeat()`）：若自由手绘多选处于预备或拖动中，立即调用取消方法清空轨迹并标记 `_freehand_cancelled = True`，消费后续拖动/释放事件，防止误触发普通移动。
   - 在 `Key_Escape`、`focusOutEvent`、模式切换、`load_shapes`、`reset_state`、`set_loading` 等既有取消入口同步挂接取消清理。

## Risks / Trade-offs

- **Windows 下 Alt 键触发菜单栏焦点**：在事件已被自由手绘多选消费时调用 `ev.accept()`，并在主窗口集成测试中验证连续使用后焦点仍留在画布。
- **高缩放倍率下的吸附半径手感**：吸附半径与采点最小步长必须在**屏幕像素空间**定义并除以 `self.scale` 换算到画布坐标，确保放大看细节或缩小看全景时闭环吸附手感一致。
- **性能**：候选矩形数量较多（如密集场景数百个矩形）时，先用折线总包围盒（`QRectF`）做一次粗筛（`bounds.intersects(shape_rect)`），再做精确线段相交或 `QPainterPath.contains`，可保证松手结算在毫秒级完成。
