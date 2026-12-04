# CUSTOM-140 自扩展功能图标补齐与顶部工具栏快捷按钮

| 项目 | 记录 |
| --- | --- |
| 状态 | 已验证（离屏专项 23/23 通过，用户实测确认通过） |
| 功能分类 | 原功能增强 / UI 图标与工具栏快捷入口 |
| 创建及更新日期 | 2026-12-02（Asia/Shanghai） |
| 工作分支 | `codex/4.2.1/selection-category-stats` |
| 起点 | `ba357d57` |
| 集成目标 | `codex/4.2.1-baseline-organization` |

> 四角括号框及专属 `scan.svg` 后来由 [CUSTOM-141](2026-12-03-retire-corner-brackets.md) 退役。本页保留原实现和验证记录。

## 问题与目标

1. 自扩展功能（视图/工作流菜单项）缺少图标，且 `open_inspector` / `open_correction_metrics` 引用的 `list-checks` 未注册到 `resources.qrc` 导致空图标。
2. 同组自扩展功能应使用统一图标以保持视觉辨识度（例如“显示矩形尺寸 / 显示尺寸规则提示 / 矩形尺寸规则...”三项共用同一图标）。
3. 在顶部主工具栏最右侧（独立工具栏按钮之后，以分隔线隔开）先添加 3 个常用自扩展功能的开启/入口按钮：**矩形中心图标显示**、**矩形框编辑**、**标注检查**。

## 修改位置与方法

| 位置 | 实施内容 |
| --- | --- |
| `anylabeling/resources/images/toolbar/*.svg` | 从本地 Lucide 1.86.0 素材库按需引入 10 个 SVG：`list-checks`、`chart-line`、`square-dot`、`scaling`、`ruler-dimension-line`、`waypoints`、`link`、`square-dashed-mouse-pointer`、`scan`、`spotlight`。 |
| `anylabeling/resources/resources.qrc` & `resources.py` | 登记上述 10 个工具栏 SVG，并为已有的 `images/common/keyboard.svg` 补加 `images/toolbar/keyboard.svg` 别名；通过 `scripts/compile_languages.py` 重编 `resources.py`。 |
| `anylabeling/views/labeling/label_widget.py` | 为所有自扩展菜单项补齐图标（同组共用）：标注检查 `list-checks`、修正成本统计 `chart-line`、矩形中心显示组 `square-dot`、矩形框编辑 `scaling`、矩形尺寸组 `ruler-dimension-line`、关键点显示组 `waypoints`、共享视图组 `link`、仅选中时显示标签 `square-dashed-mouse-pointer`、数字键提示 `keyboard`、四角括号框 `scan`、悬停聚光灯 `spotlight`；并在 `self.actions.tool` 末尾（`companion_bar_button` 之后）追加分隔线及 `self._rectangle_center_enable_action`、`self.rectangle_edge_action`、`open_inspector`。 |
| `tests/test_widgets/test_custom_feature_icons_and_toolbar.py` | 新增专项测试，覆盖 11 个图标加载、同组图标像素一致性、所有自扩展动作非空图标，以及顶部工具栏按钮位置与点击切换行为。 |

## 兼容与数据影响

仅涉及图标资源注册、菜单动作图标与顶部工具栏按钮编排，不改动标注文件格式、持久化配置结构或既有快捷键。

## 验证

- `C:\Users\20441\.conda\envs\x-anylabeling-cu12\python.exe scripts/compile_languages.py` 退出码 0。
- 离屏专项测试（Windows Conda `x-anylabeling-cu12`）：
  - `tests/test_widgets/test_custom_feature_icons_and_toolbar.py`：3 passed
  - `tests/test_widgets/test_companion_bar.py`：19 passed
  - `tests/test_labeling/test_digit_rectangle_save.py::test_digit_hint_menu_placement_persistence_and_canvas_space`：1 passed
- `black --check anylabeling/views/labeling/label_widget.py` 通过；`flake8` 未引入新告警（仅保留 6 条文件内既有告警）。
- 未覆盖项：全量回归、CI 排除的 `test_toolbar_layout.py` 与 `test_pointcloud/`、深浅主题真实窗口视觉验收。

## 迁移与回退

移植时同步带入新增的 10 个 toolbar SVG、`resources.qrc` 登记项、重编后的 `resources.py`、`label_widget.py` 图标与 `self.actions.tool` 改动及专项测试。回退时撤销上述改动并重跑 `scripts/compile_languages.py` 即可。
