## Why

`codex/4.2.1/rectangle-center-display` 分支（提交 `65270b09`）已实现矩形框中心点类别图标显示的核心模型、渲染、点击命中及 `View` 菜单开关，但目前类别符号与自定义颜色只能通过手写配置文件修改，且画布旁缺少图标与类别的对照图例。用户难以直观查看和调整各类别对应的中心点图标。

## What Changes

- **配置管理弹窗（`RectangleCenterDisplayDialog`）**：在 `View` 菜单提供 `Rectangle Center Display Manager` 入口，支持在界面内调整图标尺寸（`symbol_size`，3–40 px）、开关“选中/悬停时显示原矩形轮廓”（`show_outline_on_hover_or_select`），并按类别（`label`）增删、选择几何符号（带图标实时预览）与可选自定义颜色（留空默认跟随类别颜色），原子保存到用户配置并即时刷新画布。
- **图标图例面板（`RectangleCenterLegend`）**：在 `View` 菜单提供可勾选开关（如 `Rectangle Center Legend`），在画布区域下方/侧边展示当前图像中已标注矩形类别对应的中心图标与类别名，随切图、标注增删及配置变更实时更新。
- **国际化与验证**：补充相关菜单、弹窗与图例的中文翻译（如有资源更新同步编译），并补齐对话框、图例与主窗口联动的自动化测试。

## Capabilities

### New Capabilities

- `rectangle-center-display`：矩形框中心点类别图标显示的配置管理弹窗、图例对照面板与用户配置持久化流程。

### Modified Capabilities

- 无（复用既有 `rectangle_center_display` 配置契约与 `RectangleCenterMarkers` 渲染接口，不改变标注文件格式）。

## Impact

- 涉及 `anylabeling/views/labeling/widgets/`（新增配置管理弹窗与图例控件）、`anylabeling/views/labeling/label_widget.py`（菜单入口、图例刷新与事务保存）、`anylabeling/resources/translations/`（可选翻译更新）及 `tests/test_canvas/`。
- 仅作用于显示配置与界面交互；原始矩形框坐标、类别标签、分组与导出格式保持不变。
- 前置基础与参考实现见 [CUSTOM-137](../../docs/custom_changes/2026-12-02-rectangle-center-display.md) 与 [CUSTOM-122](../../docs/custom_changes/2026-11-13-keypoint-three-layer-expression.md)。
