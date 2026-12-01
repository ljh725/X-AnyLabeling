# CUSTOM-136：多目标视觉降噪与矩形命中预选边优化（方案）

- 状态：**方案（未实施代码）**
- 功能分类：现有画布命中/矩形边编辑增强 + 新增多标签退隐筛选与视觉降噪模式
- 创建日期、最后更新日期：2026-12-01（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1，工作分支 `codex/4.2.1/dense-visual-inspection` 从已验收的 `codex/4.2.1/detached-companion-bar`（`25713ec6`，含前置依赖 `companion_bar.py`）建立，最终集成目标为 `codex/4.2.1-baseline-organization`。
- 实现提交 / PR：尚未实施代码（仅方案与台账登记）。
- 工作区已有修改、前置依赖：
  - 前置依赖：`CUSTOM-130`（重叠矩形拖边优先级，`rectangle_edge.py`）与 `CUSTOM-135`（独立工具栏 `companion_bar.py` 及其 `FilterBar`）。
  - 工作区开工时存在其他未提交文件（`.gitignore`、`AGENTS.md`、`docs/development/README.md`、`docs/development/understand-20261112/`、`reports/openspec_audit_20261117/`、`reports/static_audit_20261201.md`、`x-anyling长期开发任务.md`），均不属于本项，保持原样未改动。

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

## 计划改动位置

详见 OpenSpec 变更：[proposal.md](../../openspec/changes/add-dense-visual-inspection/proposal.md) · [design.md](../../openspec/changes/add-dense-visual-inspection/design.md) · [tasks.md](../../openspec/changes/add-dense-visual-inspection/tasks.md) · [dense-visual-inspection spec](../../openspec/changes/add-dense-visual-inspection/specs/dense-visual-inspection/spec.md) · [rectangle-edge-adjustment delta spec](../../openspec/changes/add-dense-visual-inspection/specs/rectangle-edge-adjustment/spec.md)。

## 验证状态

- 仅完成 OpenSpec 方案起草与校验：`openspec validate add-dense-visual-inspection --strict` 通过。
- 未改动任何产品代码，未运行产品测试；待方案审定后按批次 1 → 2 → 3 实施并补充自动化与真实样本验收证据。
