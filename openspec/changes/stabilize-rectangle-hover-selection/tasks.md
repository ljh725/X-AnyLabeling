# Tasks: stabilize-rectangle-hover-selection

## 1. 对象选中机制重构（路线 1）

- [x] 1.1 在 `anylabeling/views/labeling/widgets/canvas.py` 的 `_shape_hit_candidates` 中移除未选中矩形的 Tier 1 边命中抢权分支，保留未选中框取消 Tier 0 顶点抢权与既有 `CUSTOM-130` 已选中单框优先规则。
- [x] 1.2 在 `_shape_hit_candidates` 中为 Tier 2 未选中矩形增加同量级交错重叠的当前悬停粘性判断（`prefer_overlap=True` 且无 `_overlap_cycle_shape` 时：当首位候选不是严格更小的嵌套内框且 `self.h_shape` 仍在 Tier 2 候选中时保持 `self.h_shape` 优先；大框套小框 `area(top) < area(current) * 0.7` 正常切入小框）。
- [x] 1.3 核对 `anylabeling/views/labeling/widgets/rectangle_edge.py` 的 `_preselected_rectangle_edge` 与 `_rectangle_edge_press`，确认悬停预选边与轻点/直拖分流严格只对纯框体排序首位 `hits[0]` 生效，且在四角括号框模式下进入矩形贴近自身边中段仍能正常展开与高亮边。
  - 四角括号框模式随后由 [retire-corner-brackets](../retire-corner-brackets/proposal.md) 退役。本项记录当时的验收范围。

## 2. 测试更新与回归验证

- [x] 2.1 更新既有单测中依赖旧“未选中矩形 Tier 1 边抢权 / 框外吸边”的断言（核对 `tests/test_canvas/test_selection_priority.py`、`tests/test_canvas/test_rectangle_edge_migration.py`、`tests/test_canvas/test_dimmed_shapes.py`），并新增回归用例覆盖：`A → 重叠区 → B` 单向滑动仅切换 1 次、同量级略小框不提前截胡、大框套小框正常切入小框、悬停框自身边轻点选中与一步直拖、以及 `Tab` / `Alt + 滚轮` 轮切不受粘性阻塞。
- [x] 2.2 运行 `tests/test_canvas/` 全量回归、受影响控件单测、`black --check`、`flake8` 与 `openspec validate stabilize-rectangle-hover-selection --strict`，并在真实高密重叠样本上人工复验单向滑动无乒乓高亮后更新 `CUSTOM-136` 台账。
