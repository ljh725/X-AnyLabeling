## 1. 起点复核与纯数据/筛选底座（可独立验证批次 1）

- [x] 1.1 实施开工前复核工作分支 `codex/4.2.1/refactor-info-filter-hub`、起点提交 `ab0e3a66`（基于 `codex/4.2.1/move-hover-spotlight-to-top-toolbar`，领先本地集成分支 `codex/4.2.1-baseline-organization` `1cb02b4a` 27 个前置提交）及工作区既有无关未提交文件归属；使用 Serena `s.lsp` 复核 `CompanionBarWindow`、`resolve_shape_display`、`_apply_shape_filter_visibility`、`clear_shape_filters`、`_update_selection_stats` 与 `overview` 动作的全部引用点。
- [x] 1.2 新增 `anylabeling/views/labeling/image_shape_stats.py`，实现无 Qt 依赖的单图统计计算纯函数（总数/可见数、按类别总数降序及大小写不敏感次序排列的 `类别 × 动态 shape_type` 矩阵、全图 `shape_type` 总计、非空去重 `valid_group_count`、整数优先自然升序的非空 `group_id` 计数 + `未分组` 计数且不生成 0 计数空组、空图与未命名标签哨兵处理）以及内部全量选区按数量降序汇总函数。
- [x] 1.3 扩展 `anylabeling/views/labeling/shape_filter.py`，新增 `StatsFilterCriteria`、`has_active_stats_filter`、`matches_stats_filter` 并在 `resolve_shape_display` 中实现与 `FilterBar` 条件的逻辑 AND 合成：复用 `dim/hide` 模式，保证 `invert` 仅包裹 `FilterBar` 自身条件，且区分未命名空标签与字面量标签名。
- [x] 1.4 新增 `tests/test_labeling/test_image_shape_stats.py` 并扩展 `tests/test_labeling/test_shape_filter.py`，完整覆盖空图、空标签、多类别同计数排序、动态 `shape_type` 列、稀疏组号（如 `#1, #500`）零空组生成、选区 >6 类无截断降序，以及 `stats_filter` 与 `FilterBar`（含反选、手动隐藏、临时豁免）的组合真值表。

## 2. Info & Filter Hub 界面升级与宽窄自适应布局（与第 3、4 节同一可运行批次提交）

- [x] 2.1 在 `anylabeling/views/labeling/widgets/companion_bar.py` 将配置命名空间切换为 `_SETTINGS = "info_filter_hub"`，窗口标题更新为 `self.tr("Info & Filter Hub")`，默认初始尺寸更新为 `1150 × 720`（逻辑像素，保留 `_center_on_screen` 按屏幕 `availableGeometry()` 安全截断），并移除底部 `status_bar` 上的 `selection_stats_status` 永久控件。
- [x] 2.2 升级 `FilterBar` 与顶部常驻区：在 `FilterBar` 右侧新增「数据集总览」按钮并绑定主窗口 `overview` 动作，`clear` 按钮可用条件扩展为同时感知 `stats_filter`（`invert` 保持仅感知 `FilterBar` 自身筛选）；在 `FilterBar` 下方新增常驻单行摘要条（展示 `对象 {总数 或 可见/总数} · {C}类 · {G}组 · 已选 {S}`）。
- [x] 2.3 在 `companion_bar.py` 实现统计区容器（垂直 `QSplitter` 承载上半「单图统计面板」与下半「当前选区统计面板」）：单图统计展示动态 `shape_type` 列、全图形状总计行及固定高度可滚动 `group_id` 列表，支持点击类别、形状、交叉单元格、组号或未分组行发出 `stats_filter` 切换/取消信号并高亮当前激活项；当前选区统计面板实现空选固定占位（`未选中对象`）与多类无截断数量降序列表展示。
- [x] 2.4 在 `companion_bar.py` 实现逻辑像素 `980 px / 1020 px` 防抖回差的自适应双形态切换（`>= 1020` 或初始 `>= 1000` 为水平 `outer_splitter` 左右并排一页，`<= 980` 或初始 `< 1000` 为 `QTabWidget` `操作 | 统计` 双页签，`981~1019` 保持当前形态）：保证单实例复用 `ops_container` 与 `stats_container` 不销毁重建，在从并排切向页签前预先缓存 `outer_splitter` 与各列有效 `QSplitter` 状态，并持久化 `info_filter_hub/outer_splitter` 与 `info_filter_hub/active_tab`。

## 3. 主窗口接线、刷新防抖与中文翻译资源（随第 2 节同一可运行批次提交）

- [x] 3.1 在 `anylabeling/views/labeling/label_widget.py` 将菜单与顶部按钮文案更新为 `self.tr("Info & Filter Hub")`、开关持久化键切换为 `"info_filter_hub/open"`，保存/暴露 `overview` 共享动作供 Hub `FilterBar` 调用。
- [x] 3.2 在 `label_widget.py` 接入 `_stats_filter` 状态：在 `_apply_shape_filter_visibility` 传入 `stats_filter` 并汇总实时 `visible_count`，在 `clear_shape_filters` 中一并清空 `_stats_filter`，在 `load_file` / `reset_state` 切图路径中自动重置 `_stats_filter`。
- [x] 3.3 在 `label_widget.py` 接入单图统计防抖刷新定时器（`len(shapes) > 500` 时 `50 ms` 合并，常规 `0 ms` 事件循环合并），挂载切图、新增/删除/粘贴/合并对象、改标签/分组/形状、Undo/Redo 及显隐变更入口（跳过纯顶点/框体平移），并在 `_update_selection_stats` 中实现弹出态向 Hub 内部面板与摘要条推送、归还后恢复主窗口右下角原行为的分流逻辑。
- [x] 3.4 在 `anylabeling/resources/translations/zh_CN.ts` 补齐 `Info & Filter Hub`（`信息与筛选中心`）、摘要条、操作/统计页签、单图统计表头、全图形状总计、未分组、空图与空选占位等简体中文词条，并在 `x-anylabeling-cu12` 环境运行 `scripts/compile_languages.py` 重新生成 `resources.py` 与 `zh_CN.qm`（严禁手改 `resources.py`，核对 `git diff` 无意外资源变更）。

## 4. 测试同步与专项回归补充（随核心批次同步更新）

- [x] 4.1 同步更新 3 个受改名、配置命名空间与选区统计内移影响的既有测试：`tests/test_widgets/test_companion_bar.py`、`tests/test_widgets/test_custom_feature_icons_and_toolbar.py`、`tests/test_labeling/test_selection_category_stats_integration.py`。
- [x] 4.2 在 `tests/test_widgets/test_companion_bar.py`（或独立测试模块）补齐 `info-filter-hub` 规格全场景隔离 Qt 测试：1）中英文正式名称与旧 `companion_bar/*` 键静默忽略；2）摘要条随筛选与选区实时更新及总览按钮触发；3）单图统计动态形状列、无空组、空图占位、Undo/Redo 与 `>500` 对象防抖刷新；4）点击统计项与 `FilterBar` 的 AND 叠加、反选隔离、清除联动与切图重置；5）弹出态底部状态栏移除选区统计、内部面板 >6 类完整降序、空选固定占位及关闭归还后主窗口状态栏恢复；6）`980/1020 px` 回差无闪烁切换、小屏截断、`outer_splitter` 比例与 `active_tab` 跨形态及重启恢复。

## 5. 分级验证、规格交叉同步与交付台账

- [x] 5.1 在 `x-anylabeling-cu12` 环境执行分级回归（真窗口测试附 `-vv -o faulthandler_timeout=30` 及外层硬超时，严守 `.tmp/` 配置写保护）：1）专项测试组合（`test_image_shape_stats.py`、`test_shape_filter.py`、`test_companion_bar.py`、`test_custom_feature_icons_and_toolbar.py`、`test_selection_category_stats_integration.py`）全部通过；2）受影响目录回归（`tests/test_widgets/`、`tests/test_labeling/`、`tests/test_canvas/`，排除 CI 排除的 `test_toolbar_layout.py` 与 `test_pointcloud/`）对照起点 `ab0e3a66` 零新增失败，并记录 500 对象单图统计刷新实测耗时（目标 `< 16 ms`）。
- [x] 5.2 执行静态与规格检查：全部新增与修改的源码通过 `black --check` 且 `flake8` 零新增告警；运行 `openspec validate refactor-info-filter-hub --strict` 通过。
- [x] 5.3 补充未归档关联变更交叉说明与台账收尾：在 `openspec/changes/add-detached-companion-bar/` 与 `openspec/changes/add-selection-category-stats/` 添加演进交叉注释（明确归档顺序防止旧规格覆盖新行为）；更新 `docs/custom_changes/2026-12-03-refactor-info-filter-hub.md`（`CUSTOM-143`）、`docs/custom_changes/README.md`、`openspec/PENDING_TASKS.md` 与 `docs/version-management/操作记录.md`，核对暂存区仅含本任务文件后按最小可运行批次完成本地提交。
- [ ] 5.4 真实窗口/双屏人工验收与远端操作（独立门禁）：由用户在真实窗口验证宽窄拖拽切换、双屏定位与统计点击直筛手感；远端推送、开 PR 与合入 `codex/4.2.1-baseline-organization` 仅在获用户明确授权后执行，执行前核对前置提交链状态并登记实际结果。
