## Context

当前分支 `codex/4.2.1/dense-visual-inspection`（`3ca9fd04`）的 `Canvas._shape_hit_candidates`（`anylabeling/views/labeling/widgets/canvas.py`）对未选中矩形加入了 Tier 1 边命中分支：

```python
if not shape.selected and not shape.locked:
    rectangle_edge = self._rectangle_edge_hit_for_shape(shape, point)
    if rectangle_edge is not None:
        priority = (1, rectangle_edge[0], area, -stack_index)
        candidates.append((priority, shape))
        continue
```

在两个相邻重叠矩形 A 与 B 之间单向移动鼠标时，光标依次经过 `A 内部 → B.left → A.right → B 内部`，由于 Tier 1 边命中（优先级 1）高于 Tier 2 框体内部命中（优先级 2），导致悬停焦点反复跳变为 `A → B → A → B`。

## Goals / Non-Goals

### Goals
1. 直接从对象选中机制 `_shape_hit_candidates` 根治重叠区来回高亮问题，不靠外部视觉补丁或延迟防抖掩盖。
2. 保留批次 1 中真正有价值的改进：未选中框角点不抢占 Tier 0 顶点权重（保护小目标中心），以及当前悬停矩形自身靠边时的预选边高亮、轻点选中与按住一步直拖（≥ 3.5px）。
3. 保证单向划过两个同量级交错重叠矩形时最多只发生一次焦点切换（`A → B`），同时保持大框套小框（如 `halfperson` 套 `head`）时从大框滑入小框内部能够自然切入小框。

### Non-Goals
- 不改动已选中单框 `CUSTOM-130` 逻辑（`_rectangle_edge_hit` 仍优先于 `_shape_hit_candidates`）。
- 不改动非矩形图元（`polygon`、`point`、`line`、`linestrip`、`cuboid`、`rotation`）的既有命中顺序。
- 不改动 `Tab` / `Alt + 滚轮` 轮切覆盖逻辑（`prefer_overlap=True` 时仍优先置顶 `_overlap_cycle_shape`）。

## Decisions

### 1. 移除未选中矩形的 Tier 1 边抢权
- 删除 `Canvas._shape_hit_candidates` 中未选中矩形调用 `_rectangle_edge_hit_for_shape` 生成 `(1, ...)` 候选的 8 行逻辑。
- 未选中矩形统一落入 Tier 2 框体内部命中（`shape.contains_point(point)`），排序键为 `(2, area, 0.0, -stack_index)`。
- 效果：光标跨过邻框 B 的边缘进入重叠区时，B 的边不会因为 Tier 1 权重高于 Tier 2 而强行抢走当前焦点 A。

### 2. Tier 2 同量级交错重叠的悬停粘性规则
仅移除 Tier 1 后，若 A 与 B 存在轻微面积差（例如 `area(B) = 0.92 * area(A)`），从 A 滑入 A∩B 重叠区会立即切到 B（虽然已是单次 `A → B`，但若用户本意是滑到 `A.right` 调 A 的右边，会在半途提前切给 B）。

为此，在 `_shape_hit_candidates` 排序完成后（`prefer_overlap=True`、且尚未触发 `_overlap_cycle_shape` 时），增加极简的当前悬停保持判断：
- 设 `current = self.h_shape`；若 `current` 是未选中矩形、处于 `ordered` 之中且其本身不是被严格更小的内框盖住：
  - 记首位候选 `top = ordered[0]`；
  - 若 `top is not current` 且 `top.shape_type == "rectangle"` 且 `top` 与 `current` 均来自 Tier 2 内部命中（非已选中顶点/关键点/多边形边）：
    - 严格更小的嵌套内框须同时满足几何包含和 `area(top) < area(current) * 0.7`；
    - 当 `top` **不是**严格更小的嵌套内框（即两者为同量级交错重叠）时，将 `current` 提升回 `ordered[0]`。
- **验证三条核心轨迹**：
  1. **同量级交错重叠（A 与 B 面积接近，从左往右划）**：
     - 进 A → 亮 A；
     - 进 A∩B 重叠区（无论 `area(B)` 略大于还是略小于 `area(A)`）→ 保持亮 A；
     - 抵近 `A.right` → 亮 A 及其右边（可直接一步拖边）；
     - 跨出 `A.right` 进 B 独有区 → 离开 A，平滑切亮 B。
     - 全程严格 `A → B` 单次切换，且到达 `A.right` 时绝不被 B 提前截胡。
  2. **大框套小框（`halfperson` 套 `head`，面积比通常 < 0.4）**：
     - 进 `halfperson` → 亮 `halfperson`；
     - 滑入 `head` 内部 → `area(head) < area(halfperson) * 0.7`，自然切入亮 `head`；
     - 滑出 `head` 回到 `halfperson` → 自然切回亮 `halfperson`。
  3. **显式轮切（`Tab` / `Alt + 滚轮`）**：
     - `prefer_overlap=False` 时不应用粘性（确保轮切列表顺序稳定）；轮切生效后 `_overlap_cycle_shape` 置顶覆盖，行为与现有完全一致。

### 3. 悬停预选边与一步直拖保持作用于当前焦点框自身
- `_apply_shape_hover` 继续调用 `self._preselected_rectangle_edge(hits[0], pos)`，但因 `hits[0]` 已由纯框体排序 + 粘性规则唯一确定，因此只会检查当前悬停框自身的 4 条边。
- 四角括号框模式开启时，`contains_point(pos)` 仍按完整矩形几何范围判定（不受视觉断边影响），因此光标进入矩形内部并靠近边中段（向内感应带宽内）时，依然立即展开完整实线并高亮该预选中边，支持轻点选中与 ≥ 3.5px 直拖。
  - 四角括号框模式随后由 [retire-corner-brackets](../retire-corner-brackets/proposal.md) 退役。历史悬停与拖边验收见原任务记录。
- 注意边界差异：光标停在未选中矩形**外侧**空白区（`contains_point` 为 False）时不再从框外吸边；只有进入矩形边界/内部并贴近自身四边时才亮边，从根本上避免框外路过时误吸邻框边。

## Risks / Trade-offs

- **取舍 1：完全被小内框包住的嵌套外框无法再靠“贴边滑过”抢过小内框**
  - *缓解*：真实标注场景中大外框几乎总有外露区域可直接滑入；若极少数完全重合/共边，直接通过已落地的 `Tab` / `Alt + 滚轮` 轮切，比全图所有重叠框都来回闪烁代价低得多。
- **取舍 2：既有批次 1 的部分单测断言了“外框靠边优先于内部小框”与“框外侧吸边”**
  - *缓解*：在任务 1.3 中逐条核对 `test_selection_priority.py`、`test_rectangle_edge_migration.py` 与 `test_dimmed_shapes.py`，将基于旧 Tier 1 边抢权的断言更新为新规格，并补充 `A → 重叠区 → B` 单次切换与同量级粘性测试。
