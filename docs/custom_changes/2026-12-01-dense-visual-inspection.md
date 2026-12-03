# CUSTOM-136：多目标视觉降噪与矩形命中预选边优化

- 状态：**已验证。原变更 13/13，悬停稳定化修订 5/5。**
- 功能分类：现有画布命中/矩形边编辑增强 + 新增多标签退隐筛选与视觉降噪模式
- 创建日期：2026-12-01。最后更新日期：2026-12-02（Asia/Shanghai）。
- 原始版本与基线提交：X-AnyLabeling 4.2.1，工作分支 `codex/4.2.1/dense-visual-inspection` 从已验收的 `codex/4.2.1/detached-companion-bar`（`25713ec6`，含前置依赖 `companion_bar.py`）建立，最终集成目标为 `codex/4.2.1-baseline-organization`。
- 实现提交 / PR：批次 1 为 `ae9c6071`，批次 2 为 `84c4b50c`，批次 3 从批次 2 提交继续在当前工作分支本地交付。
- 工作区已有修改、前置依赖：
  - 前置依赖：`CUSTOM-130`（重叠矩形拖边优先级，`rectangle_edge.py`）与 `CUSTOM-135`（独立工具栏 `companion_bar.py` 及其 `FilterBar`）。
  - 工作区开工时存在其他未提交文件（`.gitignore`、`AGENTS.md`、`docs/development/README.md`、`docs/development/understand-20261112/`、`reports/openspec_audit_20261117/`、`reports/static_audit_20261201.md`、`x-anyling长期开发任务.md`），均不属于本项，保持原样未改动。

> 批次 3 的四角括号框后来由 [CUSTOM-141](2026-12-03-retire-corner-brackets.md) 退役。本页保留原实现和样本验收记录。

## 问题与目标

- **背景与痛点**：
  1. 高密遮挡与多类别并存场景下（如围坐 91 框/159 重叠对/105 处近共边，以及课桌 5 类行为状态并存），未选中框全部画满 4 条闭合实线造成严重线条交叉，且单选标签“彻底隐藏”会在切图时因缺失标签重置、并丢失“已标其他类 vs 真漏标”全局上下文。
  2. `_shape_hit_candidates` 中未选中角点会抢占 Tier 0 顶点权重并吞没小目标中心，矩形缺少 Tier 1 边命中权重导致嵌套外框被内部小框按面积压死。
  3. `RectangleEdgeMixin` 仅对唯一已选中单框生效，悬停阶段无法靠指边区分重叠框或一步拖边。
- **目标方案（按 3 个最小可独立验证批次推进）**：
  - **批次 1（底层命中与悬停预选边）**：取消未选中顶点 Tier 0 抢权、为未选中矩形增加 Tier 1 边命中权重与小目标中心保护；将 `RectangleEdgeMixin` 几何判定复用至悬停临时态 `(shape, edge)`（**不新增底层边对象**），支持悬停高亮边、轻点（`< 3.5px`）选中、按住拖动（`≥ 3.5px`）无缝直拖调边。
  - **批次 2（多标签筛选 + 跨文件保持 + 视觉退隐态）**：升级 `shape_filter.py` 支持多标签集合与三态解析（`visible` / `dimmed` / `hidden`）；切图缺失标签保持勾选 `(0)` 不重置；默认使用约 15%~20% 透明度细线的视觉退隐态且点击穿透，保留漏标上下文并杜绝误选误删。
  - **批次 3（四角括号框 + 悬停聚光灯）**：未选中矩形支持仅绘制四个 L 形角臂（不削弱 Tier 1 几何边命中）；悬停聚光灯高亮当前焦点框并退隐其余、选中自动锁定聚焦，完全共线重叠处提供 `Alt + 滚轮` / `Tab` 兜底轮切与直接删除。
- **非目标范围**：
  - 不新增“矩形边”底层持久化图元对象，不修改 `Shape` 数据结构与标注 JSON 文件格式。
  - 不重启已退役的 Dense Review 独立工作区，不引入自动删重检阈值或强制分轮状态机。

## 实施与计划

| 文件 | 批次 1 改动 |
| --- | --- |
| `widgets/rectangle_edge.py` | 抽出单框几何边命中，复用图像边界容差与小框带宽。已选中的单框先处理原有边和中点把手。 |
| `widgets/canvas.py` | 按到边距离、面积和绘制顺序排列未选中矩形边。开启矩形边编辑后，悬停显示边线与调整光标，轻点选中，移动达到 3.5 屏幕像素时进入拖边，释放时提交一次撤销记录。 |

矩形边预选状态只存在于画布内存中。Ctrl 框选、Shift 单点拟合和锁定保护继续走原有入口。

| 文件 | 批次 2 改动 |
| --- | --- |
| `shape_filter.py` | 用多标签集合、组 ID 和反选解析正常显示、退隐或隐藏。手动隐藏和按类隐藏优先。 |
| `label_widget.py`、`widgets/companion_bar.py` | 在 View 菜单、右键菜单和独立工具栏勾选多个标签。切图时保留当前图缺失的标签并显示 `(0)`。状态栏显示受筛选影响的对象数。标签、显示模式与标签反选通过 QSettings 保存。 |
| `widgets/canvas.py`、`shape.py` | 以约 18% 不透明度、1 像素轮廓在前景标注下绘制退隐对象。点选、预选边、框选和组编辑跳过退隐对象。 |

筛选时手绘的新对象如果会被筛除，可在当前图片中临时显示。切图清除例外，手动隐藏与按类隐藏仍生效。组 ID 筛选沿用当前图片的范围。简体中文资源由 `scripts/compile_languages.py` 编译。

| 文件 | 批次 3 改动 |
| --- | --- |
| `shape.py` | 四角括号按边长 18% 绘制，屏幕长度限于 6–28 像素，极小框还受边长的 42% 上限约束。矩形几何仍参与完整边命中。 |
| `widgets/canvas.py`、`widgets/rectangle_edge.py` | 无选中对象时跟随悬停显示完整矩形和标签，移开光标恢复全览。选中后锁定聚光灯，其余框以退隐轮廓显示并可点击穿透。画布在悬停对象、边线或控制点变化时更新。 |
| `label_widget.py`、`widgets/companion_bar.py` | 视图菜单与独立工具栏共享「四角括号框」和「悬停聚光灯」开关，默认关闭，并通过 QSettings 恢复。 |

聚光灯开启且无选中对象时，将光标放在重叠区，用 Tab 或 Alt + 滚轮轮切。状态栏显示序号与类别。单击锁定当前框，或用 Delete 删除当前轮切目标。删除沿用画布撤销历史。

详见 OpenSpec 变更：[proposal.md](../../openspec/changes/add-dense-visual-inspection/proposal.md) · [design.md](../../openspec/changes/add-dense-visual-inspection/design.md) · [tasks.md](../../openspec/changes/add-dense-visual-inspection/tasks.md) · [dense-visual-inspection spec](../../openspec/changes/add-dense-visual-inspection/specs/dense-visual-inspection/spec.md) · [rectangle-edge-adjustment delta spec](../../openspec/changes/add-dense-visual-inspection/specs/rectangle-edge-adjustment/spec.md)。

## 验证状态

- 批次 1 在 Windows、Python 3.12、PyQt6 offscreen 环境运行完整画布回归，785 个用例和 83 个子用例通过。源码通过 Black 检查。flake8 报告的 `mouseReleaseEvent` 复杂度 22 已在起点提交复现。[验证记录](../../reports/dense_visual_inspection_20261201/REPORT.md)
- 批次 2 的定向验证、完整画布及相关目录回归见 [验证记录](../../reports/dense_visual_inspection_20261201/REPORT.md#批次-2)。
- 批次 3 已通过定向验证、完整画布回归及 Code Review 2 项 P1 修复复验（退隐框保持四角括号防闪烁、反选及 Group ID 筛选新绘临时豁免，补 2 项回归用例，定向 48 项通过）。另以一份 19 框、5 类的真实课堂图片检查括号、聚光灯和轮切效果。[验证记录](../../reports/dense_visual_inspection_20261201/REPORT.md#批次-3)
- 2026-12-02 在实际主窗口验收两份指定原图的现有标注，围坐图 92 框，课桌图 25 框、5 类。通过 Qt 事件操作和截图检查确认四角括号、聚光灯、轮切及撤销、多标签退隐与跨图保持，独立工具栏的视图开关与主窗口双向同步，重开窗口后恢复设置。任务 3.4 已勾选。[真实样本验收](../../reports/dense_visual_inspection_20261201/REPORT.md#两份真实样本视觉验收)

## 2026-12-02 重叠矩形悬停稳定化修订

- 未选中矩形按框体参与命中排序。相交时保持当前悬停，直到光标离开当前框，或进入完全被当前框包含且面积小于其 70% 的内框。Tab 和 Alt + 滚轮优先使用显式轮切。轮切随指针移动失效时恢复常规排序。
- 当前命中框的内侧边带保留边高亮、轻点选中和一步拖边。四角括号框在悬停时展开，已选中单框的边和中点把手继续优先处理。
- 定向 139 项、完整画布 805 项及 83 个子用例通过。91 框样本的同一轨迹由三次焦点切换减为一次，25 框课桌样本补测也只切换一次。真实样本使用可见 Qt 窗口回放并检查实际渲染帧，验证范围为本次悬停修订。控件和静态检查的基线问题见报告。[修订任务](../../openspec/changes/stabilize-rectangle-hover-selection/tasks.md) · [验证记录](../../reports/dense_visual_inspection_20261201/REPORT.md#重叠矩形悬停稳定化修订)
