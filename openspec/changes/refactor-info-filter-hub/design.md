## Context

本变更是总体设计蓝图 [2026-12-03-info-filter-hub-and-overview-design.md](../../2026-12-03-info-filter-hub-and-overview-design.md) 的**批次 1（主线 A 全量，覆盖第 1~4 轮锁稿结论）**。当前代码基线（`ab0e3a66`）具备以下基础：
1. `anylabeling/views/labeling/widgets/companion_bar.py` 已实现 `CompanionBarWindow` 顶层窗口、两行 `FilterBar`（`CUSTOM-142` 已移走第 3 行聚光灯按钮）、`1/2/3 列` 嵌套 `QSplitter`、底部 `QStatusBar` 镜像、非输入态快捷键透传与断副屏安全回落。
2. `anylabeling/views/labeling/shape_filter.py` 已提供 `has_active_filter` 与 `resolve_shape_display` 纯函数，支持多选 `labels`、单选 `gid`、`invert` 与 `dim/hide` 模式。
3. `anylabeling/views/labeling/selection_category_stats.py`（`CUSTOM-139`）在主窗口与 `CompanionBarWindow` 底部状态栏永久区按字母序展示前 6 个选中类别及完整 Tooltip。

在此基础上，需要将独立窗口升级为面向复杂预标注数据集单图复核的 **`Info & Filter Hub`（信息与筛选中心）**，同时保持 `label_widget.py` 外科手术式最小接入。

## Goals / Non-Goals

### Goals
- 完成用户可见文案更名（`Info & Filter Hub` / `信息与筛选中心`）与中文翻译补齐，并将 `QSettings` 持久化切换至 `info_filter_hub/*`。
- 在不改变 `FilterBar` 原有筛选下拉控件的前提下，新增「数据集总览」快捷按钮与单行常驻摘要条。
- 提供准确的当前图多维统计（对象可见/总数、类别 × 动态 `shape_type`、全图形状总计、非空 `group_id` + `未分组`）及点击直筛能力，确保与 `FilterBar` 的合成逻辑清晰无歧义。
- 在 Hub 弹出态将选区类别统计从右下角状态栏迁入统计区内部（取消 6 类截断、按数量降序、空选固定占位），同时 100% 保持单屏未弹出态原行为。
- 实现 `980 px / 1020 px` 逻辑像素回差驱动的「宽屏并排一页 / 窄窗两页签」自适应布局，跨形态切换零控件重建、零分割条比例丢失。

### Non-Goals
- 不重命名 `companion_bar.py`、`CompanionBarWindow` 或 `LabelingWidget` 既有方法/属性符号。
- 不兼容或迁移历史 `companion_bar/*` `QSettings` 键。
- 不生成计数为 `0` 的空 `group_id` 组。
- 不在本批次改造 `OverviewDialog` 内部实现。

## Decisions

### 1. 最小回归面的符号保留与 `info_filter_hub/*` 配置命名空间
- **决策**：仅更新 `tr("Info & Filter Hub")` 等 UI 字符串与 `_SETTINGS = "info_filter_hub"`（含 `label_widget.py` 中的 `info_filter_hub/open`），保留模块文件名与 Python 类/属性符号不变。历史 `companion_bar/*` 键静默忽略，不读取也不主动删除。
- **理由**：`label_widget.py` 超过 1 万行且有 3 个测试文件引用 `CompanionBarWindow` 与 `companion_bar_action`；保留内部符号可将改动收敛于业务逻辑与文案断言。

### 2. 纯函数驱动的单图统计与全量选区统计（`image_shape_stats.py`）
- **决策**：新增无 Qt 依赖的纯数据模块 `anylabeling/views/labeling/image_shape_stats.py`，输出不可变数据结构：
  - **单图统计快照**：
    - `total_count: int`、`visible_count: int`、`filter_active: bool`；
    - `shape_types: tuple[str, ...]`：当前图实际出现的 `shape_type` 集合（按全图该形状总数降序、名称字母序次序稳定排列），供表格动态生成列；
    - `category_rows`：按类别总数量降序、`(label.casefold(), label)` 次序排列，每行含 `(display_label, raw_label_key, total, per_shape_type_counts)`；`label` 为 `None` 或纯空白时统一映射为未命名桶（显示名由 `tr("(Unlabeled)")` 传入，内部用独立哨兵键区分真实字面量 `"(Unlabeled)"` 与空标签）；
    - `shape_type_totals`：全图各 `shape_type` 总数；
    - `valid_group_count: int`：`group_id is not None and str(group_id).strip() != ""` 的去重个数；
    - `group_rows`：仅包含非空去重 `group_id`（按 `(0, int(g))` 整数优先、`(1, str(g).casefold(), str(g))` 字符串次之自然升序）及其计数，末尾附 `ungrouped_count`（`group_id is None` 或空串的对象数）；**不补任何计数为 0 的空组**。
  - **内部选区统计列表**：按选中数量降序、`(label.casefold(), label)` 次序输出全部 `(label, count)`，不设 6 类截断；保留原 `selection_category_stats.py` 供单屏主窗口底部状态栏继续按原字母序前 6 类规则使用，互不干扰。
- **刷新与节流机制**：在 `LabelingWidget` 维护单次合并定时器 `_hub_stats_timer`：当 `len(self.canvas.shapes) > 500` 时设 `interval = 50 ms`，否则设 `interval = 0 ms`（事件循环末尾合并批处理），在切图、对象增删改、粘贴/合并、Undo/Redo、筛选及显隐变化时触发，纯顶点/位置拖动不触发。

### 3. `stats_filter` 与 `FilterBar` 的统一可见性合成（扩展 `shape_filter.py`）
- **决策**：定义轻量不可变条件 `StatsFilterCriteria(label=None, is_unlabeled=False, shape_type=None, group_id=None, ungrouped=False)`（点击类别行设 `label/is_unlabeled`；点击形状总计或表头设 `shape_type`；点击交叉格同时设 `label/is_unlabeled + shape_type`；点击某组设 `group_id`；点击未分组设 `ungrouped=True`；再次点击同一激活项清空为 `None`）。
- **合成公式**：在 `shape_filter.py` 新增 `matches_stats_filter(shape, stats_filter)` 并扩展 `resolve_shape_display(..., stats_filter=None)`：
  1. 若 `manually_hidden` 或 `not label_visible` -> `VISIBILITY_HIDDEN`；
  2. 若 `temp_exempt` -> `VISIBILITY_VISIBLE`；
  3. 计算 `bar_active = has_active_filter(labels, gid)` 与 `stats_active = has_active_stats_filter(stats_filter)`；若两者均为 `False` -> `VISIBILITY_VISIBLE`；
  4. `bar_ok = True if not bar_active else (matched_bar != bool(invert))`（**反选 `invert` 仅包裹 `FilterBar` 匹配结果**）；
  5. `stats_ok = True if not stats_active else matches_stats_filter(shape, stats_filter)`；
  6. 若 `bar_ok and stats_ok` -> `VISIBILITY_VISIBLE`，否则按 `filter_mode` 返回 `VISIBILITY_DIMMED` 或 `VISIBILITY_HIDDEN`。
- **联动生命周期**：
  - `FilterBar.invert` 启用条件保持 `view._has_active_shape_filter()`（仅当 `FilterBar` 自身激活时可勾选反选）；
  - `FilterBar.clear` 启用条件扩展为 `view._has_active_shape_filter() or view.has_active_stats_filter()`；`view.clear_shape_filters()` 同时重置 `FilterBar` 与 `_stats_filter`；
  - `load_file` / `reset_state` 切图时自动将 `_stats_filter` 重置为 `None`（保留 `FilterBar` 既有的跨图多标签保持语义不变）。

### 4. `980 px / 1020 px` 逻辑像素回差自适应布局与 `QSplitter` 状态保护
- **决策**：`CompanionBarWindow` 内部构建两个持久单实例容器：`self.ops_container`（承载原有 `self.splitter` 多列原生面板）与 `self.stats_container`（垂直 `QSplitter` 承载单图统计面板与当前选区统计面板，子面板不可折叠为 0），外层由 `QStackedWidget`（或同级切换容器）管理两种宿主形态：
  - **形态 0（宽屏并排，`wide`）**：水平 `self.outer_splitter` 左右放置 `[self.ops_container, self.stats_container]`，默认初始尺寸比 `[690, 460]`（60% : 40%）；
  - **形态 1（窄窗页签，`compact`）**：`self.mode_tabs`（`QTabWidget`）包含 `操作`（index 0）与 `统计`（index 1）两个页签，默认停在 `操作`（或恢复 `info_filter_hub/active_tab`）。
- **回差切换状态机**：
  - 首次构造完成恢复几何与小屏 `boundedTo(availableGeometry)` 截断后，以 `self.width() >= 1000` 决定初始形态；
  - 在 `resizeEvent` 中按逻辑像素宽度施加回差：当前为 `compact` 且 `width >= 1020` 时切至 `wide`；当前为 `wide` 且 `width <= 980` 时切至 `compact`；`981 <= width <= 1019` 不动作。
- **分割条状态无损保存顺序**：
  - 维护内存缓存 `self._cached_outer_splitter_state: QByteArray | None`（初始化读取 `info_filter_hub/outer_splitter`）；
  - 从 `wide` 切往 `compact` **执行控件迁移前**，当 `self.outer_splitter` 两侧尺寸均 `> 0` 时，先捕获 `self._cached_outer_splitter_state = self.outer_splitter.saveState()` 并调用 `self._save_splitters()` 缓存操作区各列比例；
  - 从 `compact` 切回 `wide` **完成控件挂载后**，若存在有效 `_cached_outer_splitter_state` 则调用 `restoreState()`，否则设置 `[600, 400]` 默认比例；
  - `save_layout()` 退出保存时：若当前为 `wide` 则直接保存实时 `outer_splitter.saveState()`，若当前为 `compact` 则写回 `_cached_outer_splitter_state`（绝不用隐藏态零尺寸覆盖用户已调好的左右比例），同时保存 `info_filter_hub/active_tab`。

### 5. 提交批次与未归档规格同步策略
- **提交批次**：
  - **提交 1（纯逻辑与基础筛选层）**：新增 `image_shape_stats.py`、扩展 `shape_filter.py` 及对应纯函数单元测试（`test_image_shape_stats.py`、`test_shape_filter.py`），独立可测且不影响现有 UI；
  - **提交 2（Hub 窗口升级、主窗口接入、翻译资源与集成测试）**：更新 `companion_bar.py`、`label_widget.py`、`zh_CN.ts` 及重编资源产物，同步更新 3 个既有测试并补齐 Hub 自适应与统计联动专项测试（同一可运行提交，避免中间态 UI 断言断裂）；
  - **提交 3（规格交叉标注与台账收尾）**：同步未归档旧变更说明、`CUSTOM-143`、`openspec/PENDING_TASKS.md` 与 `docs/version-management/操作记录.md`。
- **未归档规格交叉同步**：实施收尾时，在未归档的 `openspec/changes/add-detached-companion-bar/` 与 `openspec/changes/add-selection-category-stats/` 中补充交叉演进说明（注明命名空间切换为 `info_filter_hub/*` 以及弹出态右下角选区统计已迁入 Hub 内部统计区），固定后续归档先后顺序，防止旧条款回写覆盖新行为。

## Risks / Trade-offs

- **风险 1：`reparent` 切换 `wide / compact` 时触发 `ShowToParent / HideToParent` 导致列可见性误判或焦点丢失**
  - *缓解*：在 `_switch_layout_mode()` 期间设置 `_switching_layout_mode = True` 屏蔽中间态信号，挂载完成后统一调用一次 `_update_column_visibility()` 并恢复原焦点控件（若焦点控件仍可见）。
- **风险 2：空标签 `""` 与真实名为 `"(Unlabeled)"` 的标签在点击统计筛选时混淆**
  - *缓解*：`StatsFilterCriteria` 使用布尔字段 `is_unlabeled=True` 专门匹配 `not (shape.label and shape.label.strip())`，与字面标签名 `label="(Unlabeled)"` 严格区分。
- **风险 3：离屏测试环境下窗口 `resize()` 与屏幕 `availableGeometry()` 交互导致默认宽度被意外截断**
  - *缓解*：测试中显式校验当前虚拟屏幕可用宽度（Qt offscreen 默认通常为 `1920×1080` 或 `800×600`），对自适应回差测试同时覆盖显式 `resize(1150, 720) -> resize(990, 720) -> resize(970, 720) -> resize(1010, 720) -> resize(1030, 720)` 序列与虚拟窄屏几何注入。
