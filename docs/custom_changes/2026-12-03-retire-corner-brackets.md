# CUSTOM-141：四角括号框功能退役

- 状态：已验证（本地）
- 功能分类：原功能移除 / 画布渲染与视图入口精简
- 创建日期、最后更新日期：2026-12-03（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1；工作分支 `codex/4.2.1/retire-corner-brackets`；起点提交 `23515fc8`（源自 `codex/4.2.1/selection-category-stats`，比计划集成目标 `codex/4.2.1-baseline-organization` `1cb02b4a` 多 21 个前置提交）
- 实现提交 / PR：`3dbf74aa71ce6e64b51478c4f79664b2d3440a7b`。PR 待授权。
- 本地提交已保存。推送、PR 和合入均待授权，集成目标为 `codex/4.2.1-baseline-organization`。
- 工作区已有修改、前置依赖：依赖 `CUSTOM-136`（`add-dense-visual-inspection` 批次 3）与 `CUSTOM-140`（`6dda128b` 自定义图标）；工作区另有其他未提交文档与配置文件，本任务不纳入。

## 问题与目标

- **目标**：定向退役「四角括号框（Corner Brackets）」渲染模式、菜单项、独立工具栏 `Companion Bar` 快捷按钮、专属 `scan.svg` 图标与中文翻译词条，减少画布渲染分支与界面控件维护成本。
- **不在本项中的范围**：完整保留多标签集合筛选与跨文件保持、视觉退隐态（Dimming）与点击穿透、悬停聚光灯（Hover Spotlight）及完全共线兜底轮切、矩形边预选与一步拖边、矩形中心点显示及独立工具栏 `Companion Bar`。

## 修改位置与方法

| 文件 / 函数 | 原行为 | 改后行为 | 迁移注意事项 |
| --- | --- | --- | --- |
| `anylabeling/views/labeling/shape.py` (`_rectangle_brackets`、`_paint_dimmed`、`paint`) | `corner_brackets=True` 时未选中及退隐矩形仅绘制四个 L 形角臂 | 移除 `_rectangle_brackets` 及 `corner_brackets` 参数与分支，矩形始终按标准完整四边绘制 | 同步清理所有 `shape.paint(..., corner_brackets=...)` 调用点 |
| `anylabeling/views/labeling/widgets/canvas.py` (`corner_brackets_enabled`、`set_corner_brackets_enabled`、`_uses_corner_brackets`、`_paint_dimmed_shapes`、`paintEvent`) | 维护四角括号开关状态并在掩码/轮廓绘制时分流 | 移除开关属性、辅助方法及三处绘制接线 | 保留 `hover_spotlight_enabled` 与 `_paint_dimmed_shapes` 其余逻辑 |
| `anylabeling/views/labeling/label_widget.py` (`corner_brackets_action`) | 在 `View` 菜单注册 `Corner Brackets` 动作并绑定 `dense_visual_inspection/corner_brackets` | 移除 `corner_brackets_action` 注册 | 保留 `_add_inspection_view_action` 供 `hover_spotlight_action` 使用 |
| `anylabeling/views/labeling/widgets/companion_bar.py` (`FilterBar`) | 在 `inspection_controls` 放置四角括号与悬停聚光灯两个按钮 | 移除 `view.corner_brackets_action` 按钮，保留 `view.hover_spotlight_action` | 确认 `QHBoxLayout` 对齐与状态同步正常 |
| `anylabeling/resources/` (`images/toolbar/scan.svg`、`resources.qrc`、`resources.py`、`translations/zh_CN.ts` 及 `.qm`) | 注册 `scan.svg` 与 `Corner Brackets` 中文翻译 | 确认零其他调用者后移除并运行 `scripts/compile_languages.py` 重编 | 禁止手改 `resources.py` |

## 兼容与数据影响

- **标注数据格式**：无影响（纯前端视图渲染模式，不写入标注 JSON，不影响导出）。
- **旧配置兼容**：历史 `QSettings` 中若残留 `dense_visual_inspection/corner_brackets=true`，应用静默忽略该键，不报错弹窗、不重新激活四角括号渲染，也不删除同组下的 `dense_visual_inspection/hover_spotlight` 等现行有效配置。
- **规格同步**：已从未归档的 [密集视觉检查规格](../../openspec/changes/add-dense-visual-inspection/specs/dense-visual-inspection/spec.md) 移除四角括号渲染与开关要求。归档时按 [任务 5.3](../../openspec/changes/retire-corner-brackets/tasks.md#5-验证文档同步与交付收尾) 核对主规格与退役要求一致。

## 验证

- Windows、`x-anylabeling-cu12` 与 PyQt6 offscreen。新增旧配置启动、双端状态同步和四边绘制的回归覆盖。启动复验 3 项通过，专项 165 项及 4 个子用例通过。
- 已运行仓库编译脚本。Qt 资源由 245 项减至 244 项，仅删除 `scan.svg`，共有资源仅 `zh_CN.qm` 变化，中文翻译查询仅 `Corner Brackets` 一项变化。
- 四个改动的产品源码通过 Black。Flake8 保留基线 7 条诊断，其中 `Shape.paint` 的复杂度由 55 降至 54。OpenSpec 全部 40 项 strict 校验通过。
- 目录回归共 1,271 项及 100 个子用例通过。11 项及 2 个子用例失败均在 `23515fc8` 复现，本次新增失败为 0。标注目录触及超时后，从新旧版本的同一文件边界补跑剩余用例。全量回归、工具栏布局、点云及物理双屏和真实图片人工验收未覆盖。 [验证报告](../../reports/retire_corner_brackets_20261203/REPORT.md)

## 迁移与回退

- **合入前核对**：`23515fc8` 领先 `codex/4.2.1-baseline-organization`（`1cb02b4a`）21 个前置提交，获授权开 PR 或合入前须先核对前置提交集成状态与 PR 实际文件范围。
- **定向回退**：本功能退役以最小批次独立提交；若需恢复四角括号框，可针对退役实现提交执行 `git revert`，无需整体回退历史快照。

## 后续修订

| 日期 | 原因 | 实际改动 / 提交 | 验证结果 |
| --- | --- | --- | --- |
| 2026-12-03 | 建立独立工作分支并落盘退役 OpenSpec 初版方案 | 方案提交 `d1c93f7a` | `openspec validate retire-corner-brackets --strict` 通过；未实施代码 |
| 2026-12-03 | 首轮复核补齐起点验证状态、21 个前置提交说明、规格冲突与 CUSTOM-141 方案记录 | 方案提交 `c5e1ad0a` | `openspec validate retire-corner-brackets --strict` 通过；未实施代码 |
| 2026-12-03 | 二轮复核明确可运行提交批次、基线对照回归门槛、规格验收对应、唯一同步路径及本地/远端交付边界 | 方案提交 `738f44e9` | `openspec validate retire-corner-brackets --strict` 通过 |
| 2026-12-03 | 退役渲染、菜单、工具栏入口及专属资源，补充旧配置与完整轮廓回归 | 实现提交 `3dbf74aa` | 专项 165 项及 4 个子用例通过 |
