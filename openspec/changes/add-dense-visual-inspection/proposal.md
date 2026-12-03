## Why

在课堂围坐密集遮挡（如 91 框 / 159 对重叠 / 105 处近共边 / 总边框长近 30,000 px）与多类别行为课桌（如 5 类行为状态并存、框边压住手部/书本细节）两类真实标注复核场景中，现有画布视图与筛选/命中机制存在三处直接痛点：

1. **视觉信息层过载与上下文割裂**：
   - 未选中态下所有矩形框以同等粗细的完整闭合实线绘制，近共边与嵌套形成纵横交错的“井字网”，易产生视觉伪矩形并遮挡关键动作细节。
   - 现有标签筛选仅支持单选且采用“0/1 彻底隐藏”：切图时若新图不含当前标签会静默重置为空；且彻底隐藏其他类别后，用户无法一眼区分“已标其他类”与“真漏标”，也容易把同目标重复检出框一并藏掉。
2. **重叠与小目标的底层命中缺陷**：
   - `_shape_hit_candidates` 中 Tier 0（顶点优先）未区分已选中与未选中对象，未选中框角点会抢占悬停与点击，小目标四角 `epsilon` 甚至会合并吞掉中心区。
   - 矩形（`rectangle`）缺少 Tier 1 边命中权重，只能落入 Tier 2 按面积最小优先，导致嵌套外框或大重检框即使光标紧贴其边缘，仍被内部小框按面积压死。
3. **矩形边编辑仅限已选中单框**：
   - `RectangleEdgeMixin._rectangle_edge_hit` 仅在唯一已选中单框上生效，悬停（预选中）阶段无法靠“指边”辨识重叠框，也无法在识别偏框后一步拖边调整。

本提案将**视觉信息层降噪**与**命中交互层治本优化**整合为一套轻量、原生画布内完成的方案，按 **3 个可独立验证的最小批次** 推进，不引入独立复核工作区，也不修改标注 JSON 数据格式或新增底层图元对象。

## What Changes

### 批次 1：底层命中权重重构与悬停预选中矩形边
- 重构 `Canvas._shape_hit_candidates` 命中分层：
  - **Tier 0（顶点与既有选中边）**：仅对已选中框生效，取消未选中框顶点抢权，保留既有 `CUSTOM-130` 选中边优先规则。
  - **Tier 1（新增矩形边命中）**：对未选中可交互矩形增加边命中权重，排序键为 `(到边距离, 面积, -stack_index)`；复用 `RectangleEdgeMixin` 的小框自适应向内收缩带宽规则，保障小目标中心至少保留 50% 框体命中区。
  - **Tier 2（框体内部命中）**：保留按 `(面积, -stack_index)` 排序。
- 将 `RectangleEdgeMixin` 几何判定扩展至悬停预选中态（纯临时视图态 `_hover_rect_edge: tuple[Shape, str] | None`，不新增底层边对象）：
  - 悬停命中未选中矩形边时高亮该框与对应边并切换水平/垂直调整光标。
  - 无修饰键左键操作按移动死区（3~4px）自然分流：单击（< 死区）直接选中该矩形；按住拖动（≥ 死区）自动选中并无缝接管进现有 `EdgeDrag` 拖边流程（一次 Undo）；`locked` 框不触发预选边高亮与直拖，带 `Ctrl`/`Shift` 修饰键时不触发直拖。

### 批次 2：多标签筛选、跨文件保持与视觉退隐态（Dimming）
- 升级 `shape_filter.py` 纯规则层：从单标签字符串升级为多标签集合 `labels: set[str]`，并引入三态可见结果（`visible` / `dimmed` / `hidden`），保持手动隐藏与单类显隐的最高优先级不变。
- 修复 `update_combo_box` 切图重置问题：筛选状态与当前图像解耦，切换图片时即使新图不含已选标签（计数显示 `0`）也绝不清空筛选条件，并支持通过 `QSettings` 跨文件/跨会话保持。
- 在独立工具栏 `FilterBar`（及主界面筛选入口）提供多选标签芯片/勾选交互与 **“视觉退隐 / 彻底隐藏”** 切换（默认视觉退隐）：
  - 退隐态框以约 15%~20% 透明度细线绘制、不填充、不绘制标签文本，且在 `_shape_hit_candidates` 与框选中直接跳过（点击穿透、不可误选误删）。
  - 筛选激活且存在退隐/隐藏框时，在状态栏/筛选栏给出显性计数提示，新建非筛选类框时临时豁免可见以防“画完即失”误判。

### 批次 3：四角括号框与悬停聚光灯（含完全共线兜底轮切）

> 四角括号框已由 [retire-corner-brackets](../retire-corner-brackets/proposal.md) 退役，以下保留批次 3 的原始方案。

- 在 `Shape.paint` 中为 `rectangle` 新增 **四角括号框（Corner Brackets）** 一键视图开关：
  - 未选中且非聚光灯焦点的矩形仅绘制 4 个 L 形直角边（每角取对应边长约 18%，带屏幕像素上下限钳制），砍掉 ~65%~70% 边框线条交叉；悬停或选中时立即展开为完整 4 条实线。
  - 开启四角括号时，Tier 1 矩形边命中仍按完整几何边判定，靠近空白边中段即可触发展开与预选中边。
- 在 `Canvas` 中新增 **悬停聚光灯（Hover Spotlight）** 一键视图开关：
  - 悬停态：光标命中某框时，仅该焦点框（完整实线 + 标签）100% 高亮，其余非退隐可见框自动降为退隐态；移至空白处立即恢复。
  - 选中态：单击选中某框后聚光灯自动锁定在当前选中框上（周围框退隐且点击穿透），点空白自动恢复。
  - 完全共线/同像素重叠兜底：光标下存在多个候选框时，支持 `Alt + 滚轮`（与 `Tab`）在当前位置候选队列内循环切换焦点框，可直接按 `Delete` 删除重复检出框或单击锁定编辑。
- 三个视图开关（退隐/隐藏、四角括号、悬停聚光灯）同步接入 `View` 菜单与快捷入口，并沿用现有显示参数持久化机制。

## Capabilities

### New Capabilities

- `dense-visual-inspection`：定义多标签集合筛选、跨文件保持、三态视觉退隐（Dimming）与点击穿透、矩形四角括号渲染模式，以及悬停聚光灯与完全共线兜底轮切行为。

### Modified Capabilities

- `rectangle-edge-adjustment`：在保持既有选中矩形边编辑与 `CUSTOM-130` 选中边优先规则不变的前提下，重构 `_shape_hit_candidates` 分层权重（取消未选中顶点抢权、新增未选中矩形边 Tier 1 权重、小目标自适应收缩带宽），并将矩形边判定与视觉高亮扩展至悬停预选中态与单击/直拖分流。

## Non-Goals

- 不新增“矩形边”底层持久化图元对象，不修改 `Shape` 数据结构或标注 JSON 文件格式。
- 不引入独立重型复核工作区（不再重启已退役的 Dense Review 模式），也不引入自动删除重复框的算法阈值或强制分轮状态机。
- 不重复实现已有的“仅选中时显示标签”与“隐藏背景图形”能力，仅保证新视图开关与其行为一致、不冲突。
- 不破坏现有 `CUSTOM-117`（`Ctrl` 框选）、`CUSTOM-101`（`Shift` 单点拟合）、`CUSTOM-130`（已选中矩形拖边优先）与 `CUSTOM-135`（独立工具栏弹出/归还）行为。

## Impact

- 批次 1 涉及：`anylabeling/views/labeling/widgets/canvas.py`、`anylabeling/views/labeling/widgets/rectangle_edge.py` 及对应画布单测。
- 批次 2 涉及：`anylabeling/views/labeling/shape_filter.py`、`anylabeling/views/labeling/label_widget.py`、`anylabeling/views/labeling/widgets/companion_bar.py`、`anylabeling/views/labeling/widgets/canvas.py` 及筛选/控件单测。
- 批次 3 涉及：`anylabeling/views/labeling/shape.py`、`anylabeling/views/labeling/widgets/canvas.py`、`anylabeling/views/labeling/label_widget.py`、`anylabeling/views/labeling/widgets/companion_bar.py` 及渲染/交互单测。
- 分支前置依赖：本方案批次 2 扩展 `companion_bar.py` 中的 `FilterBar`，因此工作分支 `codex/4.2.1/dense-visual-inspection` 从已验收的 `codex/4.2.1/detached-companion-bar`（`25713ec6`）拉出，最终集成目标为 `codex/4.2.1-baseline-organization`。
