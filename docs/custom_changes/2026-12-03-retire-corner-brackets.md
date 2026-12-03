# CUSTOM-141：四角括号框功能退役

- 状态：方案
- 功能分类：原功能移除 / 画布渲染与视图入口精简
- 创建日期、最后更新日期：2026-12-03（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1；工作分支 `codex/4.2.1/retire-corner-brackets`；起点提交 `23515fc8`（源自 `codex/4.2.1/selection-category-stats`，比计划集成目标 `codex/4.2.1-baseline-organization` `1cb02b4a` 多 21 个前置提交）
- 实现提交 / PR：无（方案规划提交：`d1c93f7a`、`c5e1ad0a`）
- 工作区已有修改、前置依赖：依赖 `CUSTOM-136`（`add-dense-visual-inspection` 批次 3）与 `CUSTOM-140`（`6dda128b` 自定义图标）；工作区另有其他未提交文档与配置文件，本任务不纳入。

## 问题与目标

- **目标**：定向退役「四角括号框（Corner Brackets）」渲染模式、菜单项、独立工具栏 `Companion Bar` 快捷按钮、专属 `scan.svg` 图标与中文翻译词条，减少画布渲染分支与界面控件维护成本。
- **不在本项中的范围**：完整保留多标签集合筛选与跨文件保持、视觉退隐态（Dimming）与点击穿透、悬停聚光灯（Hover Spotlight）及完全共线兜底轮切、矩形边预选与一步拖边、矩形中心点显示及独立工具栏 `Companion Bar`。

## 修改位置与方法

| 文件 / 函数 | 原行为 | 改后行为（计划） | 迁移注意事项 |
| --- | --- | --- | --- |
| `anylabeling/views/labeling/shape.py` (`_rectangle_brackets`、`_paint_dimmed`、`paint`) | `corner_brackets=True` 时未选中及退隐矩形仅绘制四个 L 形角臂 | 移除 `_rectangle_brackets` 及 `corner_brackets` 参数与分支，矩形始终按标准完整四边绘制 | 同步清理所有 `shape.paint(..., corner_brackets=...)` 调用点 |
| `anylabeling/views/labeling/widgets/canvas.py` (`corner_brackets_enabled`、`set_corner_brackets_enabled`、`_uses_corner_brackets`、`_paint_dimmed_shapes`、`paintEvent`) | 维护四角括号开关状态并在掩码/轮廓绘制时分流 | 移除开关属性、辅助方法及三处绘制接线 | 保留 `hover_spotlight_enabled` 与 `_paint_dimmed_shapes` 其余逻辑 |
| `anylabeling/views/labeling/label_widget.py` (`corner_brackets_action`) | 在 `View` 菜单注册 `Corner Brackets` 动作并绑定 `dense_visual_inspection/corner_brackets` | 移除 `corner_brackets_action` 注册 | 保留 `_add_inspection_view_action` 供 `hover_spotlight_action` 使用 |
| `anylabeling/views/labeling/widgets/companion_bar.py` (`FilterBar`) | 在 `inspection_controls` 放置四角括号与悬停聚光灯两个按钮 | 移除 `view.corner_brackets_action` 按钮，保留 `view.hover_spotlight_action` | 确认 `QHBoxLayout` 对齐与状态同步正常 |
| `anylabeling/resources/` (`images/toolbar/scan.svg`、`resources.qrc`、`resources.py`、`translations/zh_CN.ts` 及 `.qm`) | 注册 `scan.svg` 与 `Corner Brackets` 中文翻译 | 确认零其他调用者后移除并运行 `scripts/compile_languages.py` 重编 | 禁止手改 `resources.py` |

## 兼容与数据影响

- **标注数据格式**：无影响（纯前端视图渲染模式，不写入标注 JSON，不影响导出）。
- **旧配置兼容**：历史 `QSettings` 中若残留 `dense_visual_inspection/corner_brackets=true`，应用静默忽略该键，不报错弹窗、不重新激活四角括号渲染，也不删除同组下的 `dense_visual_inspection/hover_spotlight` 等现行有效配置。
- **规格同步**：实施与归档前须按 [tasks.md](../../openspec/changes/retire-corner-brackets/tasks.md) 任务 5.3 处理未归档旧规格 `openspec/changes/add-dense-visual-inspection/specs/dense-visual-inspection/spec.md` 的冲突条款（L29-L40、L56-L61），避免相反条款进入主规格。

## 验证

- **计划验证**：
  - 在 `x-anylabeling-cu12` 环境运行 `tests/test_canvas` 与 `tests/test_widgets` 相关用例（排除 `test_toolbar_layout.py` 与 `test_pointcloud`），对真窗口用例加 `-vv -o faulthandler_timeout=30` 及外层超时。
  - 新增兼容回归测试：预置 `dense_visual_inspection/corner_brackets=true` 启动主窗口验证无报错且矩形完整绘制。
  - 运行 `black --check .`、`flake8` 与 `openspec validate retire-corner-brackets --strict`。
- **实际结果（当前为方案阶段）**：
  - 已完成 `openspec validate retire-corner-brackets --strict`（通过）。
  - 尚未实施代码修改，未运行产品测试、`black` 或 `flake8`。起点 `23515fc8` 为文档提交，本身未重新运行产品测试；前置功能验证见 `CUSTOM-136`、`CUSTOM-139`、`CUSTOM-140`。

## 迁移与回退

- **合入前核对**：`23515fc8` 领先 `codex/4.2.1-baseline-organization`（`1cb02b4a`）21 个前置提交，获授权开 PR 或合入前须先核对前置提交集成状态与 PR 实际文件范围。
- **定向回退**：本功能退役以最小批次独立提交；若需恢复四角括号框，可针对退役实现提交执行 `git revert`，无需整体回退历史快照。

## 后续修订

| 日期 | 原因 | 实际改动 / 提交 | 验证结果 |
| --- | --- | --- | --- |
| 2026-12-03 | 建立独立工作分支并落盘退役 OpenSpec 初版方案 | 方案提交 `d1c93f7a` | `openspec validate retire-corner-brackets --strict` 通过；未实施代码 |
| 2026-12-03 | 首轮复核补齐起点验证状态、21 个前置提交说明、规格冲突与 CUSTOM-141 方案记录 | 方案提交 `c5e1ad0a` | `openspec validate retire-corner-brackets --strict` 通过；未实施代码 |
| 2026-12-03 | 二轮复核明确可运行提交批次、基线对照回归门槛、规格验收对应、唯一同步路径及本地/远端交付边界 | 本轮方案修订（见最新提交） | `openspec validate retire-corner-brackets --strict` 通过；未实施代码 |
