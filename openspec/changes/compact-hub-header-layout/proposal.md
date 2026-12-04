## Why

当前「信息与筛选中心（Info & Filter Hub）」的顶部控制区（`FilterBar` + 摘要条）在真实窗口中占用了 **4 行纵向堆叠布局**，且第 1 行的「类别」和「组号」下拉控件被横向拉宽为超长条、「显示模式」与「列数」被挤到第 3 行、「数据集总览」缺少图标且未与列数选择器靠右成组，导致顶部视觉松散、浪费纵向空间。对照目标设计效果图，需将顶部区域收紧为**两行紧凑布局**：第 1 行单行水平排布全部筛选与视图控制，第 2 行独立呈现带底色边框的常驻摘要条。

## What Changes

- **第 1 行单行紧凑筛选工具栏（`FilterBar`）**：
  - 将原 3 行 `QGridLayout` 重构为单行 `QHBoxLayout`；
  - 左侧紧凑依次排布：`标签` 下拉按钮（内置标题，去掉独立前缀 `QLabel` 与横向拉伸）、`组号` 下拉框（内置 `组号` / `组号 #N` 文本，去掉独立前缀 `QLabel` 与横向拉伸）、`显示` 模式下拉框（紧凑显示 `显示: 退隐` / `显示: 隐藏`，悬停 Tooltip 保留完整说明）、`反选` 复选框（简短文案，Tooltip 保留完整说明）、`清除` 按钮（简短文案，Tooltip 保留完整说明）；
  - 中间弹性留白（`addStretch(1)`）；
  - 右侧紧凑成组排布：`列数` 下拉框（`1 列 / 2 列 / 3 列`）与带 `chart-column` 图标的「数据集总览」按钮。
- **第 2 行常驻摘要条带**：
  - 将摘要条封装为带柔和浅底色与细圆角边框的水平条带（`QFrame`），左侧显示 `对象 {总数 或 可见/总数} · {C}类 · {G}组 · 已选 {S}`，右侧在筛选生效时轻量显示 `filter_status`（不额外撑开第 3 行）。
- **保持控件属性与既有交互 100% 兼容**：
  - 保留 `FilterBar` 上的 `label`、`group_id`、`mode`、`invert`、`clear`、`columns`、`overview`、`filter_status` 全部属性与原有信号/数据契约；
  - 同步更新 `zh_CN.ts` 简体中文短文案翻译并重新编译 Qt 资源。

## Capabilities

### New Capabilities

- `hub-header-layout`：定义「信息与筛选中心（Info & Filter Hub）」顶部区域的紧凑两行水平布局、控件左右分组、图标展示、带底色摘要条及筛选状态右侧内嵌契约。

### Modified Capabilities

- 无（前置变更 `refactor-info-filter-hub` 尚未归档至 `openspec/specs/`，主规格目录中尚无对应主规格文件）。

## Non-Goals

- 不改动 `Info & Filter Hub` 主内容区的 `980/1020 px` 自适应切换、多列面板、单图统计、选区统计或快捷键透传逻辑。
- 不改动 `shape_filter.py` 筛选规则或 `OverviewDialog` 内部实现。
- 不改动 `info_filter_hub/*` 持久化配置键结构。

## Impact

- **生产代码**：`anylabeling/views/labeling/widgets/companion_bar.py`（重构 `FilterBar` 布局与文案、`CompanionBarWindow` 摘要条容器及 `filter_status` 位置）。
- **翻译与资源**：`anylabeling/resources/translations/zh_CN.ts` 及通过 `scripts/compile_languages.py` 重新编译生成的 `resources.py` / `zh_CN.qm`。
- **测试**：`tests/test_widgets/test_companion_bar.py`（补充单行布局几何对齐、图标非空、窄窗不溢出及两行总高度验证）。
