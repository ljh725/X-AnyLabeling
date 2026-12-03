## Why

在 `CUSTOM-136`（`add-dense-visual-inspection`）实测中发现，批次 1 将**未选中矩形的边命中（Tier 1）**放入全局对象竞争排序 `_shape_hit_candidates` 后，在两个重叠矩形（A 与 B）之间单向滑动鼠标时，会产生严重的“乒乓高亮”现象：

1. 光标在 A 独有区 → 命中 A 内部 → **A 高亮**；
2. 跨过 B 的左边进入重叠区 → 命中 B 的边（Tier 1 抢权）→ **切为 B 高亮**；
3. 继续滑动靠近 A 的右边 → 命中 A 的边（Tier 1 再次抢权）→ **切回 A 高亮**；
4. 跨出 A 的右边进入 B 独有区 → 命中 B 内部 → **再次切回 B 高亮**。

仅仅单向划过两个相邻重叠框，就会触发 **`A → B → A → B`** 4 次视觉切换；在开启「悬停聚光灯」的高密图（如 91 框围坐场景）中，每次跨边都会引起全画布背景反复闪烁，反而加重视觉疲劳。

根本原因在于“未选中矩形的边”不应参与全局对象竞争排序。按确认的**路线 1**，直接修正对象选中机制本身：取消未选中矩形的 Tier 1 边抢权，回归纯粹的框体选中排序，并仅对当前已悬停的对象自身提供预选边高亮与一步拖边。

## What Changes

- **移除未选中矩形的 Tier 1 边抢权**：
  - 在 `Canvas._shape_hit_candidates` 中删除未选中矩形调用 `_rectangle_edge_hit_for_shape` 抢占 Tier 1 优先级的分支。
  - 保留已验证有效的**取消未选中框 Tier 0 顶点抢权**优化（防止未选中角点吞没小目标中心），保留既有 `CUSTOM-130` 已选中单框边与中点把手最高优先级。
- **未选中矩形回归纯粹框体命中 + 重叠区单向稳定切换**：
  - 未选中矩形仅通过 Tier 2 框体内部命中（`contains_point`）参与排序（面积小优先、同面积按绘制栈序）。
  - 在同量级交错重叠区中（两个互不包含、面积相近的未选中框重叠），保持当前已悬停对象 `h_shape` 的排序粘性，直到光标离开当前框或进入严格更小的嵌套内框（如面积 `< 当前框 × 0.7`）才切换，确保单向划过重叠区严格呈现 **`A → B` 单次切换**，彻底消除 `A → B → A → B` 来回高亮。
- **悬停预选边仅作用于当前悬停框自身**：
  - 保留 `RectangleEdgeMixin._preselected_rectangle_edge(hits[0], pos)` 与轻点选中（`< 3.5px`）/ 按住直拖（`≥ 3.5px`）能力，但只在已由框体排序确定的当前焦点框 `hits[0]` 自身边缘上生效；非焦点邻框的边不再越级抢夺焦点。
  - 若大外框与小内框完全重合且外框边被小内框覆盖，用户从外框外露区域滑入，或在重叠处使用已有的 `Tab` / `Alt + 滚轮` 轮切焦点。
- **更新测试与规格对齐**：
  - 更新受批次 1 Tier 1 边抢权变更影响的既有单测（`test_selection_priority.py`、`test_rectangle_edge_migration.py`、`test_dimmed_shapes.py`），并新增 `A → 重叠区 → B` 单次切换不闪烁、同量级交错粘性与大框套小框切入回归用例。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `rectangle-edge-adjustment`：修订未选中矩形的命中排序与悬停预选边规则——移除未选中矩形 Tier 1 边抢权，改为纯框体内部命中（小框优先 + 同量级交错重叠保持当前悬停稳定），悬停预选边与一步直拖仅作用于当前已悬停矩形自身，彻底消除重叠区双向滑动时的乒乓高亮。

## Non-Goals

- 不修改已选中唯一矩形的 `CUSTOM-130` 优先拖边、中点把手、边界对称容差与偏移保真拖动行为。
- 不修改多标签跨文件筛选、视觉退隐态（Dimming）、四角括号框、悬停聚光灯与 `Tab` / `Alt + 滚轮` 轮切交互。
  - 四角括号框随后由 [retire-corner-brackets](../retire-corner-brackets/proposal.md) 退役。
- 不新增任何 UI 开关、配置项或底层持久化边对象，不修改标注 JSON 格式。
- 不引入聚光灯时间防抖定时器（保持零延迟跟手，先从对象选中机制根治闪烁）。

## Impact

- 计划修改源码：`anylabeling/views/labeling/widgets/canvas.py`（`_shape_hit_candidates` 移除未选中矩形 Tier 1 边分支并补充同量级交错粘性），视边界核对微调 `anylabeling/views/labeling/widgets/rectangle_edge.py`（确保 `_rectangle_edge_press` 仅对纯框体排序第一候选 `hits[0]` 检测预选边）。
- 计划更新与新增单测：`tests/test_canvas/test_selection_priority.py`、`tests/test_canvas/test_rectangle_edge_migration.py`、`tests/test_canvas/test_dimmed_shapes.py`。
- 与现有未归档变更的关系：本提案作为 `add-dense-visual-inspection`（`CUSTOM-136`）的后续修订执行方案，取代其批次 1 中“未选中矩形 Tier 1 边抢权”设计；合入/归档时以本规格为准。
