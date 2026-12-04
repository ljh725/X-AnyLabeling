## Why

当前独立工具栏（`Companion Bar`，`CUSTOM-135`）仅承担了主窗口右侧面板迁出、顶部 `Label / Group ID` 筛选与底部状态栏消息镜像，存在四项痛点：
1. **命名与中文缺失**：窗口标题与菜单仍写死英文 `"Companion Bar"` 且无中文翻译，无法体现“信息汇总 + 统计筛查 + 面板操作”的核心定位；
2. **缺少当前图片级统计与快速筛查**：面对复杂预标注数据集（多类别、多目标、混合形状），缺少对当前图对象总数、类别 × `shape_type` 交叉分布、全图形状总计与 `group_id` 分组的即时统计及点击直筛能力；
3. **框选统计偏置截断**：现有选中对象类别统计（`CUSTOM-139`）在分离窗口打开时仍塞在右下角细窄状态栏且超过 6 类被截断，无法完整直观检视大面积框选结果；
4. **同屏拥挤与宽窄适配不足**：新增单图统计与选区统计后，若直接堆叠在原有面板上方会严重挤压高频滚动的「对象」与「文件」列表，需要支持宽屏双栏一页并排、窄窗口自动退回双页签的自适应布局。

## What Changes

- **BREAKING（仅配置命名空间）**：将独立窗口用户可见名称统一升级为 **`Info & Filter Hub` / `信息与筛选中心`**，并将 `QSettings` 配置命名空间从 `companion_bar/*` 切换为 **`info_filter_hub/*`**（不做旧 `companion_bar/*` 配置键兼容迁移；保留内部模块路径 `companion_bar.py` 与类名 `CompanionBarWindow` 不变以控制回归面）。
- **新增常驻摘要条与数据集总览快捷入口**：
  - 在 `FilterBar` 右侧新增「数据集总览（Overview）」触发按钮，与主窗口 `View -> Overview` 动作同源；
  - 在 `FilterBar` 下方新增单行常驻摘要条：`对象 {总数 或 可见/总数} · {C}类 · {G}组 · 已选 {S}`，不随内容区页签切换隐藏。
- **新增单图实时统计与点击直筛联动**：
  - 新增纯计算模块（如 `image_shape_stats.py`）与统计面板，基于 `canvas.shapes` 实时汇总：对象总数（筛选激活时显示 `可见/总数`）、按数量降序排列的 `类别 × 动态 shape_type` 明细、全图 `shape_type` 总计、以及固定高度可滚动的非空 `group_id` 计数 + `未分组` 计数（不生成计数为 0 的空组）；空图显示明确占位，空标签归入 `(Unlabeled) / (未命名)`；支持 `>500` 对象 `50 ms` 防抖合并；
  - 点击统计面板中的任意 `类别`、`shape_type`、`类别 × shape_type` 交叉项、`group_id` 或 `未分组` 时，激活单图快速筛选 `stats_filter`（再点取消）：扩展 `shape_filter.py` 与 `FilterBar` 现有筛选取 **逻辑 AND 叠加**，复用 `dim/hide` 显示模式，`FilterBar` 反选仅作用于 `FilterBar` 自身条件，点击 `Clear Filters` 一并清空二者，切换图片时自动重置 `stats_filter`，不改动 `FilterBar` 原有下拉控件。
- **框选统计移入窗口内部**：
  - Hub 弹出时移除其底部 `status_bar` 右下角的 `selection_stats_status`，改由统计区内的「当前选区统计」专属面板完整展示 `已选总数 + 全部选中类别及数量`（取消 6 类截断，按数量降序排列，空选时固定占位显示 `未选中对象`）；
  - 主窗口未弹出 Hub（单屏默认态）及关闭 Hub 归还面板后，主窗口右下角状态栏保持现有 6 类摘要 + 完整 Tooltip 行为完全不变。
- **宽窄自适应双形态布局**：
  - 默认窗口尺寸调整为 `1150 × 720`（逻辑像素，按所在屏幕 `availableGeometry()` 安全截断）；
  - 采用逻辑像素 **40 px 防抖回差（`980 px / 1020 px`）**：宽屏（`>= 1020 px`，首次初始化 `>= 1000 px`）下通过外层水平 `QSplitter` 将「操作区（左 ~60%）」与「统计区（右 ~40%）」合并为一页并排展示；窄窗（`<= 980 px`）下自动退回 `操作 | 统计` 两页签（默认停在「操作」）；
  - 跨形态切换单实例复用控件不销毁重建，切换前预先缓存有效 `QSplitter` 比例，新增持久化 `info_filter_hub/outer_splitter` 与 `info_filter_hub/active_tab`。

## Capabilities

### New Capabilities

- `info-filter-hub`：定义 `Info & Filter Hub`（信息与筛选中心）的命名与 `info_filter_hub/*` 持久化契约、常驻筛选栏总览入口与摘要条、单图多维统计及点击直筛合成规则、弹出态选区统计内移与单屏兼容边界、以及 `980/1020 px` 回差驱动的宽屏并排 / 窄窗双页签自适应布局行为。

### Modified Capabilities

- 无（前置变更 `add-detached-companion-bar`、`add-dense-visual-inspection` 与 `add-selection-category-stats` 均尚未归档至 `openspec/specs/`，主规格目录中尚无对应主规格文件；实施收尾时在任务清单中同步记录对相关未归档变更规格与定制文档的更新标注及归档顺序约束）。

## Non-Goals

- 不修改主窗口未弹出 Hub（单屏默认态）下的右侧栏布局、画布右键筛选子菜单或主窗口右下角选区统计原行为。
- 不在内部采用 `QMainWindow + QDockWidget` 自由拼图、顶部抽屉或拆出第三个统计浮动窗口。
- 不在本批次修改 `OverviewDialog` 内部功能、模态性或后台扫描（归属后续独立变更 `upgrade-overview-multiview-filter` 与 `add-overview-jump-and-selection`；本批次仅在 Hub `FilterBar` 提供触发既有 `overview` 动作的快捷按钮）。
- 不重命名 `companion_bar.py` 模块路径、`CompanionBarWindow` 类名及 `LabelingWidget` 既有内部方法/属性名，也不做旧 `companion_bar/*` `QSettings` 键迁移。
- 不修改标注 JSON 文件结构或导出格式。

## Impact

- **生产代码**：
  - 新增纯统计模块：`anylabeling/views/labeling/image_shape_stats.py`（单图对象/类别×形状/分组汇总及全量选区按数量降序汇总纯函数）
  - 扩展筛选纯函数：`anylabeling/views/labeling/shape_filter.py`（支持 `stats_filter` 的 `label` / `shape_type` / `group_id` / `ungrouped` 与既有 `FilterBar` 条件 AND 合成及反选隔离）
  - 升级独立窗口：`anylabeling/views/labeling/widgets/companion_bar.py`（更名文案与 `info_filter_hub` 命名空间、`FilterBar` 总览按钮、常驻摘要条、单图统计与当前选区统计面板、点击筛选信号、`980/1020 px` 宽窄自适应容器与 `outer_splitter` / `active_tab` 持久化）
  - 薄接入协调：`anylabeling/views/labeling/label_widget.py`（更名菜单/按钮文案与 `info_filter_hub/open` 键、挂载 `stats_filter` 状态与清除/切图重置钩子、接入防抖单图统计刷新与弹出态选区统计分流、暴露 `overview` 共享动作）
- **翻译与资源**：`anylabeling/resources/translations/zh_CN.ts` 及通过 `scripts/compile_languages.py` 重新编译生成的资源产物（`resources.py` / `zh_CN.qm`）。
- **测试**：
  - 同步既有测试：`tests/test_widgets/test_companion_bar.py`、`tests/test_widgets/test_custom_feature_icons_and_toolbar.py`、`tests/test_labeling/test_selection_category_stats_integration.py`、`tests/test_labeling/test_shape_filter.py`
  - 新增专项测试：`tests/test_labeling/test_image_shape_stats.py`（纯函数与节流/边界）及 `tests/test_widgets/test_companion_bar.py` 扩展用例（自适应回差、分割条跨形态保持、单图统计点击筛选联动、选区统计内移）
- **版本与分支基线**：
  - 工作分支：`codex/4.2.1/refactor-info-filter-hub`
  - 起点提交：`ab0e3a66`（源自 `codex/4.2.1/move-hover-spotlight-to-top-toolbar`，完整包含 `CUSTOM-135`、`CUSTOM-136`、`CUSTOM-139`、`CUSTOM-141`、`CUSTOM-142` 前置依赖；起点验证见 `CUSTOM-142`）
  - 计划合入目标：`codex/4.2.1-baseline-organization`（建分支时位于 `1cb02b4a`，`ab0e3a66` 领先其 27 个前置提交；远端推送、开 PR 与合入须待用户明确授权并核对前置链集成状态）
