## Why

「四角括号框（Corner Brackets）」最初在 `add-dense-visual-inspection` 批次 3 中作为密集矩形视觉减负实验能力引入，用于在未选中状态下隐藏矩形四边中段、仅绘制四个 L 形角臂。在实际标注使用中，该模式已不再需要继续维护，保留其独立视图开关、工具栏按钮、图标资源与绘制分支会增加 `View` 菜单、独立工具栏 `FilterBar` 及 `Shape.paint` / `Canvas.paintEvent` 渲染路径的复杂度。将四角括号框定向退役可精简界面与渲染逻辑，同时完整保留同批次的其他密集视觉降噪能力。

## What Changes

- **BREAKING**：移除「四角括号框（Corner Brackets）」视图开关、独立工具栏快捷按钮、`Shape` 与 `Canvas` 渲染分支、专属图标及中文翻译词条；旧配置中残留的 `QSettings` 键 `dense_visual_inspection/corner_brackets` 不得再激活四角括号渲染。
- **保留其余密集视觉降噪与矩形交互能力**：完整保留多标签集合筛选与跨文件保持、视觉退隐态（Dimming）与点击穿透、悬停聚光灯（Hover Spotlight）及完全共线兜底轮切（`Alt + 滚轮` / `Tab`）、矩形边预选与一步拖边、矩形中心点显示以及独立工具栏 `Companion Bar`。
- **清理专属资源与测试**：移除无其他调用者的 `images/toolbar/scan.svg` 资源注册及 `zh_CN.ts` 中的 `Corner Brackets` 词条并按仓库脚本重编资源；移除纯四角括号专项测试，更新共用测试文件，并补充旧 `QSettings` 键启动兼容的回归测试。
- **同步台账与交叉引用**：登记定制改动记录（`docs/custom_changes/`）与版本台账，更新 `openspec/PENDING_TASKS.md` 及相关历史文档的退役交叉引用。

## Capabilities

### New Capabilities

- `corner-brackets-retirement`：定义四角括号框功能退役后的产品边界、渲染回退行为、旧 `QSettings` 键兼容约束，以及相邻视觉降噪能力的保留契约。

### Modified Capabilities

- 无（原引入该功能的 `add-dense-visual-inspection` 尚未归档至 `openspec/specs/`，主规格目录中无对应规格文件；实施时在任务清单中同步记录对未归档变更及定制文档的交叉标注）。

## Impact

- **生产代码**：
  - `anylabeling/views/labeling/shape.py`（移除 `_rectangle_brackets` 及 `_paint_dimmed` / `paint` 的 `corner_brackets` 参数与分支）
  - `anylabeling/views/labeling/widgets/canvas.py`（移除 `corner_brackets_enabled`、`set_corner_brackets_enabled`、`_uses_corner_brackets` 及绘制调用点传参）
  - `anylabeling/views/labeling/label_widget.py`（移除 `corner_brackets_action` 注册，保留 `_add_inspection_view_action` 供 `hover_spotlight_action` 使用）
  - `anylabeling/views/labeling/widgets/companion_bar.py`（从 `FilterBar` 移除 `corner_brackets_action` 按钮，保留 `hover_spotlight_action`）
- **资源与翻译**：`anylabeling/resources/images/toolbar/scan.svg`、`anylabeling/resources/resources.qrc`、`anylabeling/resources/resources.py`、`anylabeling/resources/translations/zh_CN.ts` 及编译产物 `.qm`。
- **测试**：`tests/test_canvas/test_dimmed_shapes.py`、`tests/test_canvas/test_rectangle_edge_migration.py`、`tests/test_widgets/test_companion_bar.py`、`tests/test_widgets/test_custom_feature_icons_and_toolbar.py`。
- **数据格式**：无影响。四角括号框为纯前端视图渲染开关，不写入标注 JSON，也不影响导出格式。
- **版本与分支基线**：
  - 工作分支：`codex/4.2.1/retire-corner-brackets`
  - 起点提交：`23515fc8`（源自 `codex/4.2.1/selection-category-stats`，包含待退役的 `add-dense-visual-inspection` 批次 3 及 `6dda128b` 自定义图标改动；前置功能验证见 `CUSTOM-136`/`CUSTOM-139`/`CUSTOM-140`，`23515fc8` 为文档提交，本身未重新运行产品测试）
  - 计划合入目标：`codex/4.2.1-baseline-organization`（建分支时位于 `1cb02b4a`，为 `23515fc8` 的祖先，`23515fc8` 领先其 21 个前置提交；若直接面向 `codex/4.2.1-baseline-organization` 开 PR，该 21 个前置提交会一并进入比较范围，获授权后须先核对前置提交集成状态与实际 PR 范围）
