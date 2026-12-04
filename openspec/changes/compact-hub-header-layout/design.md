## Context

`refactor-info-filter-hub`（`CUSTOM-143`）实施后，顶部 `FilterBar` 沿用了早期 3 行 `QGridLayout` 结构并在下方叠加了一行无底色 `QLabel` 摘要条，实际渲染出现 4 行纵向堆叠且类别/组号控件过宽。本次变更按目标效果图将其收紧为两行紧凑布局，释放更多垂直空间给对象列表、文件列表与单图统计区。

## Goals / Non-Goals

### Goals
- 顶部 `FilterBar` 收敛为 1 行 `QHBoxLayout`，左侧 `标签 · 组号 · 显示 · 反选 · 清除`，右侧 `列数 · 图标+数据集总览`。
- 摘要条收敛为独立 1 行带浅底色圆角条带（`QFrame`），左侧放核心汇总计数，右侧放按需显示的 `filter_status`。
- 在默认 `1150 px` 宽屏与 `790 px` 窄窗下均保持单行工具栏完整可见、无控件横向过度拉伸。
- 保持全部既有 `FilterBar` 属性名与 `itemData` 契约不变，不破坏既有集成测试。

### Non-Goals
- 不引入新的自定义绘制控件或复杂流式换行布局；标准紧凑控件在 560 px 以上宽度均可单行容纳。

## Decisions

### 1. 内联前缀替代独立 `QLabel`
- **决策**：移除 `FilterBar` 中原 `Label` / `Group ID` 两个独立 `QLabel`，改为控件自描述文本：
  - `self.label`：未选中时显示 `Label`（中文 `标签`），选中 N 项时显示 `Label (N)`（中文 `标签 (N)`），`SizePolicy.Maximum`；
  - `self.group_id`：`"-1"` 项显示 `Group ID`（中文 `组号`），具体组号显示 `Group ID #<gid>`（中文 `组号 #<gid>`），`SizeAdjustPolicy.AdjustToContents`，`itemData` 保持原字符串值不变；
  - `self.mode`：紧凑显示 `Display: Dim` / `Display: Hide`（中文 `显示: 退隐` / `显示: 隐藏`），`itemData` 保持 `"dim"` / `"hide"`，完整原说明放入 `toolTip`；
  - `self.invert` / `self.clear`：短文案 `Invert` / `Clear`（中文 `反选` / `清除`），完整原说明放入 `toolTip`；
  - `self.overview`：直接复用 `view.actions.overview.icon()` 显示柱状图图标。

### 2. 摘要条带与 `filter_status` 合并至第 2 行
- **决策**：在 `CompanionBarWindow` 中使用 `self.summary_bar`（`QFrame`，通过轻量 QSS 设置柔和半透明底色与圆角边框，适配浅色/深色主题）包裹 `QHBoxLayout([self.summary, stretch, self.filter_bar.filter_status])`。`self.filter_bar.filter_status` 仍挂载为 `FilterBar` 的公开属性引用，避免破坏外部调用与测试断言。
