# CUSTOM-142 将悬停聚光按钮移动到顶部工具栏

| 项目 | 记录 |
| --- | --- |
| 状态 | 已验证（专项 23/23 通过，受影响目录回归零新增失败，待用户真实窗口视觉确认） |
| 功能分类 | 原功能增强 / 顶部工具栏按钮编排 |
| 创建及更新日期 | 2026-12-03（Asia/Shanghai） |
| 工作分支 | `codex/4.2.1/move-hover-spotlight-to-top-toolbar` |
| 起点 | `2b51bc6f`（`codex/4.2.1/retire-corner-brackets`） |
| 集成目标 | `codex/4.2.1-baseline-organization` |

## 问题与目标

四角括号框在 [CUSTOM-141](2026-12-03-retire-corner-brackets.md) 退役后，独立工具栏（`CompanionBarWindow`）筛选区第 3 行仅剩“悬停聚光（`hover_spotlight_action`）”一个按钮，既占一行高度又与主窗口顶部工具栏的快捷开关分散。本次将其移动至顶部工具栏最右侧的定制功能按钮区，与视图菜单继续共享同一个 `QAction`。

## 修改位置与方法

| 位置 | 实施内容 |
| --- | --- |
| `anylabeling/views/labeling/label_widget.py` | 在 `self.actions.tool` 末尾的定制功能区（分隔线之后）加入 `self.hover_spotlight_action`，位于 `self.rectangle_edge_action` 与 `open_inspector` 之间；视图菜单保留该动作。 |
| `anylabeling/views/labeling/widgets/companion_bar.py` | 移除 `FilterBar.__init__` 中原第 3 行仅含 `spotlight_button` 的 `inspection_controls` 布局。 |
| `tests/test_widgets/test_custom_feature_icons_and_toolbar.py` | 更新 `test_top_toolbar_custom_feature_buttons_placement`，断言顶部工具栏定制功能区包含 `hover_spotlight_action`（位于 `rectangle_edge_action` 与 `open_inspector` 之间），图标非空且点击可同步切换 `canvas.hover_spotlight_enabled`。 |
| `tests/test_widgets/test_companion_bar.py` | 更新 `test_inspection_actions_are_shared_and_restore_on_restart` 与 `test_retired_corner_brackets_setting_is_ignored`，断言悬停聚光按钮在视图菜单与顶部工具栏共享并持久化，且不再出现在独立工具栏 `filter_bar` 中。 |

## 兼容与数据影响

仅调整按钮放置位置，不改动 `QSettings` 键名（`dense_visual_inspection/hover_spotlight`）、图标资源、标注文件格式或画布聚光灯交互行为。

## 验证

- 离屏专项测试（Windows Conda `x-anylabeling-cu12`）：
  - `tests/test_widgets/test_custom_feature_icons_and_toolbar.py` + `tests/test_widgets/test_companion_bar.py`：23 passed（85.14s）。
- 受影响目录回归（排除 CI 排除的 `tests/test_widgets/test_toolbar_layout.py`）：
  - `tests/test_widgets` + `tests/test_canvas/test_dimmed_shapes.py`：89 passed，2 subtests passed，2 failed；仅有的 2 项失败均来自与本任务无关的基线既有失败 `tests/test_widgets/test_canvas_adjustment.py`。
- 代码规范：
  - `black --check anylabeling/views/labeling/label_widget.py anylabeling/views/labeling/widgets/companion_bar.py` 通过；
  - `flake8` 对 `companion_bar.py` 与 `test_custom_feature_icons_and_toolbar.py` 零告警，`label_widget.py` 与 `test_companion_bar.py` 仅保留既有告警，零新增。
- 未覆盖项：全量回归、CI 排除的 `tests/test_widgets/test_toolbar_layout.py` 与 `tests/test_pointcloud/`、真实屏幕深浅主题视觉验收。

## 迁移与回退

本改动仅依赖单一提交，直接 `git revert` 对应提交即可完整回退。
