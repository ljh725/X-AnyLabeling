# hub-header-layout Specification

## Purpose
定义「信息与筛选中心（Info & Filter Hub）」顶部控制区的紧凑两行布局规格，使筛选控件单行水平对齐、列数与带图标的数据集总览按钮靠右成组，并将常驻摘要条与筛选命中提示收拢在独立的第 2 行条带中。
## Requirements
### Requirement: 顶部筛选工具栏单行左右分组紧凑布局
`Info & Filter Hub` 顶部 `FilterBar` SHALL 采用单行水平布局（`QHBoxLayout`）：左侧依次紧凑排布 `标签` 下拉按钮、`组号` 下拉框、`显示` 模式下拉框、`反选` 复选框与 `清除` 按钮（不出现横向拉伸占满半屏的长条控件）；右侧通过弹性留白分隔并依次排布 `列数` 下拉框与带图标的「数据集总览」按钮。

#### Scenario: 宽屏与常规窗口下顶部筛选栏全部控件位于同一水平行且左右分组清晰
- **WHEN** 用户打开 `Info & Filter Hub` 并在默认 `1150 × 720` 宽度或 `800 × 720` 宽度下查看顶部筛选栏
- **THEN** `label`、`group_id`、`mode`、`invert`、`clear`、`columns` 与 `overview` 全部控件的垂直中心位于同一水平行内
- **AND** 左侧顺序为 `label < group_id < mode < invert < clear`，右侧顺序为 `columns < overview` 且 `overview` 按钮图标非空

### Requirement: 独立第 2 行常驻摘要条带内嵌筛选状态
`Info & Filter Hub` SHALL 在顶部筛选工具栏正下方渲染独立的第 2 行常驻摘要条带（带柔和底色与边框），左侧展示 `对象 {总数 或 可见/总数} · {类别数}类 · {有效组数}组 · 已选 {已选数}`，右侧在筛选生效时显示 `filter_status` 文本（未激活筛选时隐藏），不因 `filter_status` 额外增加第 3 行高度。

#### Scenario: 激活筛选后摘要条与筛选提示同行展示且顶部总计仅两行
- **WHEN** 用户在 `Info & Filter Hub` 中激活标签退隐筛选并查看顶部区域
- **THEN** `summary` 与 `filter_status` 位于筛选工具栏正下方的同一水平摘要条带内，左为对象/类别/组/选区摘要，右为退隐对象计数提示
- **AND** `FilterBar` 与摘要条带保持既有筛选双向同步、`Clear` 清除联动及总览入口触发行为不变

