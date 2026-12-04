## 1. 自由手绘状态机与事件入口

- [x] 1.1 在 `Canvas` 新增自由手绘多选独立状态字段与清理/取消方法（不与 `_marquee_*` 耦合），并在 `Key_Escape`、`focusOutEvent`、模式切换、`load_shapes`、`reset_state`、`set_loading` 挂接取消入口，覆盖 AFS-02。
- [x] 1.2 在 `Canvas.mousePressEvent`、`mouseMoveEvent`、`mouseReleaseEvent` 与 `keyReleaseEvent` 接入编辑模式 `Alt + 左键` 启动、最小屏幕步长采点、拖动阈值判断、提前松开 `Alt` 立即取消以及 `Alt` 事件消费，保持顶点橡皮擦与 `Ctrl + 左键` 框选优先级不变，覆盖 AFS-01、AFS-02、AFS-03。

## 2. 双模式几何判定与候选过滤

- [x] 2.1 实现矩形中心图标模式（`rectangle_center_markers.preferences.enabled == True`）的起点屏幕吸附半径判定、离开起点区检测、严格闭环校验及 `WindingFill` 闭合多边形包含 `rectangle_center(shape)` 计算，覆盖 AFS-04、AFS-05、AFS-06。
- [x] 2.2 实现原生矩形框模式（`enabled == False`）的折线包围盒粗筛与精确折线-矩形重叠判定（点在矩形内、线段穿过矩形内部或与四边相交），确保仅包围不相交时不误选，覆盖 AFS-07、AFS-08。
- [x] 2.3 实现追加选中与候选过滤：仅选 `shape_type == "rectangle"`，跳过隐藏与退隐标注，允许选中锁定标注，不产生撤销记录与脏状态，覆盖 AFS-09。

## 3. 画布视觉预览渲染

- [x] 3.1 在 `Canvas.paintEvent` 新增自由手绘轨迹绘制：中心图标模式下绘制折线、起点吸附参考圆环及闭环后的高亮圆环与半透明闭合填充；原生模式下绘制开放自由折线预览（cosmetic pen，缩放下线宽稳定），覆盖 AFS-04、AFS-05、AFS-07。

## 4. 自动化测试与交付收尾

- [x] 4.1 新增 `tests/test_canvas/test_alt_freehand_selection.py`，覆盖双模式几何命中、起点吸附闭环与未闭环取消、自交 `WindingFill` 容错、原生划线不误选、追加选中、对象类型与可见/退隐/锁定过滤、中途松开 `Alt` 及与顶点橡皮擦/`Ctrl + 框选` 隔离（AFS-01 至 AFS-09）。
- [x] 4.2 新增主窗口集成测试（`tests/test_labeling/test_alt_freehand_selection_integration.py`），验证离屏真实窗口下标注列表同步、批量操作启用、双模式切换以及不产生脏状态/撤销记录。
- [x] 4.3 运行受影响测试目录、`black --check`、`flake8`，登记 `docs/custom_changes/`（新 CUSTOM 编号）与 `docs/version-management/操作记录.md`，并同步更新 `openspec/PENDING_TASKS.md`。
