# 信息与筛选中心（Info & Filter Hub）与数据集统计总览强化 · 总体设计方案

- **方案状态**：方案（已锁稿，未实施）
- **创建与锁稿日期**：2026-12-03（Asia/Shanghai）
- **目标基线**：X-AnyLabeling 4.2.1（集成分支 `codex/4.2.1-baseline-organization`）
- **文档定位**：本文件为跨模块总体设计蓝图（SSOT），已合并全部 5 轮需求锁稿结论及设计评审修正项。后续按第 7 节拆分为 **3 个独立 OpenSpec 变更** 逐批立项、实施验证，并在各批次立项/交付时于 `docs/custom_changes/README.md` 分配对应 `CUSTOM-xxx` 编号。

---

## 0. 范围总览与核心场景基线

| 轮次 | 所属主线 | 模块需求 | 主要涉及代码 | 状态 |
| --- | --- | --- | --- | --- |
| **第 1 轮** | 主线 A：独立窗口 | 功能改名与配置命名空间切换 | [companion_bar.py](../anylabeling/views/labeling/widgets/companion_bar.py)、[label_widget.py](../anylabeling/views/labeling/label_widget.py)、`zh_CN.ts` | ✅ 已锁稿 |
| **第 2 轮** | 主线 A：独立窗口 | 单图统计展示与统计点击筛选 | [companion_bar.py](../anylabeling/views/labeling/widgets/companion_bar.py)、[shape_filter.py](../anylabeling/views/labeling/shape_filter.py)、[label_widget.py](../anylabeling/views/labeling/label_widget.py) | ✅ 已锁稿 |
| **第 3 轮** | 主线 A：独立窗口 | 框选统计移入窗口内部 | [selection_category_stats.py](../anylabeling/views/labeling/selection_category_stats.py)、[companion_bar.py](../anylabeling/views/labeling/widgets/companion_bar.py)、[label_widget.py](../anylabeling/views/labeling/label_widget.py) | ✅ 已锁稿 |
| **第 4 轮** | 主线 A：独立窗口 | 宽窄自适应窗口布局重设计 | [companion_bar.py](../anylabeling/views/labeling/widgets/companion_bar.py)、[label_widget.py](../anylabeling/views/labeling/label_widget.py) | ✅ 已锁稿 |
| **第 5 轮** | 主线 B：统计总览 | 数据集统计总览全面强化 | [overview_dialog.py](../anylabeling/views/labeling/widgets/overview_dialog.py)、`utils/dataset_scan.py`（拟新增）、[label_widget.py](../anylabeling/views/labeling/label_widget.py) | ✅ 已锁稿 |

### 复杂预标注数据集定义与三大审核打法

- **复杂数据集判定基线**（满足任意两条即属目标场景）：
  1. 标签总数 > 500 个；
  2. 单图平均对象数 > 15 个；
  3. 标签类别 > 2 类。
- **三大高频审核打法**：
  - **打法 1（按图片查重检/漏检极值）**：在按场景粗分类的图片子集中，按单图对象总数排序或按数值区间筛选——数量异常偏多大概率存在重复检出，异常偏少（或为 0）大概率存在漏检。
  - **打法 2（查越界异常类别）**：数据集规定仅允许特定类别（或不超过 N 类），筛出类别数超标或含白名单外类别的图片与对象。
  - **打法 3（查混入非法 `shape_type`）**：数据集规定仅使用特定标注形状（如仅矩形框 + 关键点），筛出混入集合外第三种形状的图片与对象。

---

## 1. 第 1 轮锁稿：功能改名与符号/配置边界

- **用户可见正式名称**：
  - **英文名**：`Info & Filter Hub`（用于窗口标题、`View` 菜单项、顶部工具栏按钮 Tooltip 及 `tr()` 源字符串）。
  - **中文名**：`信息与筛选中心`（写入 `anylabeling/resources/translations/zh_CN.ts`，并通过 `scripts/compile_languages.py` 重新编译生成资源）。
- **代码内部符号边界（最小回归面原则）**：
  - **只改 UI 文案与配置键前缀，不重命名内部模块与类/方法符号**：保留 `anylabeling/views/labeling/widgets/companion_bar.py` 文件路径、`CompanionBarWindow` 类名，以及 `LabelingWidget` 上的 `_companion_bar`、`companion_bar_action`、`companion_bar_button`、`toggle_companion_bar`、`detach_to_companion_bar`、`attach_from_companion_bar` 符号不变，避免在万行 `label_widget.py` 中引发无谓重命名扩散。
- **配置持久化命名空间**：
  - 将 `QSettings` 命名空间前缀统一改为 `info_filter_hub/*`（替换原 `companion_bar/*`），**不做旧 `companion_bar/*` 键的兼容读取或迁移**。
  - **存量键与新增键区分**：现有代码已实现 `open`（`label_widget.py`）及 `geometry`、`screen`、`column_count`、`splitter_state/<n>/*`（`companion_bar.py`）的读写，上述 5 项直接切入 `info_filter_hub/*` 命名空间沿用；第 4 轮新增 `info_filter_hub/outer_splitter` 与 `info_filter_hub/active_tab` 两项新键。
- **受影响既有测试清单**（实施时须同步更新窗口标题、Action 文案与配置键断言）：
  1. `tests/test_widgets/test_companion_bar.py`
  2. `tests/test_widgets/test_custom_feature_icons_and_toolbar.py`
  3. `tests/test_labeling/test_selection_category_stats_integration.py`

---

## 2. 第 2 轮锁稿：单图统计展示与统计点击筛选规则

### 2.1 统计指标与排序口径（数据源：`canvas.shapes`）
- **对象总数**：
  - 无任何激活筛选（`FilterBar` 与统计点击筛选均未激活）时显示 `总数`；
  - 任一筛选激活时显示 `可见数 / 总数`（分子为最终判定为 `VISIBILITY_VISIBLE` 的对象数，分母为 `len(canvas.shapes)`）。
- **类别 × `shape_type` 交叉细分**：
  - 显示当前图去重类别总数；
  - 列出每个类别的总对象数，以及该类别在当前图各实际出现的 `shape_type` 下的细分计数（动态列，按当前图实际出现的 `shape_type` 生成，不写死固定形状）；
  - 类别行按**类别总数量降序**排列，数量相同时按 `(label.casefold(), label)` 字母序稳定兜底；
  - 额外保留一行**全图维度的 `shape_type` 总计**。
- **`group_id` 统计（不显示空组）**：
  - **有效组数**：严格定义为当前图 `canvas.shapes` 中 `group_id is not None`（且非空字符串）的去重个数；
  - **分组明细**：**不生成、不显示计数为 0 的空组**；仅列出当前图实际存在对象的非空 `group_id`（按整数优先、字符串次之的自然升序排列）及其对象数，末尾单独列出 `未分组`（`group_id is None` 的对象数）；
  - **长列表处理**：分组区域采用**固定高度可滚动视图**展示。
- **空图与空标签口径**：
  - 当前图 `canvas.shapes` 为空时显示明确空状态文案：`当前图片无标注对象`（`No objects in current image`）；
  - `shape.label` 为空或纯空白字符时，统一归入 `(未命名)` / `(Unlabeled)`。

### 2.2 统计项点击筛选与现有 `FilterBar` 的合成规则
- **交互入口**：点击单图统计区中的某个 `类别`、某个 `shape_type`、某个 `类别 × shape_type` 单元格、某个 `group_id` 或 `未分组` 行时，激活统计快速筛选状态 `stats_filter`（高亮当前激活项；再次点击同一激活项取消筛选）。**不修改、不反向同步顶部 `FilterBar` 下拉框的选中项，也不在 `FilterBar` 上新增 `shape_type` 下拉控件**。
- **合成逻辑（统一走 `shape_filter.py`）**：
  1. **逻辑“与（AND）”叠加**：当 `FilterBar` 筛选与 `stats_filter` 同时存在时，对象必须**同时满足** `FilterBar` 条件（含其反选计算结果）**且**满足 `stats_filter` 条件。
  2. **显示模式复用**：`stats_filter` 复用 `FilterBar` 当前选中的显示模式（`dim` 变暗 / `hide` 隐藏）；手动隐藏对象与类别级不可见依然具有最高隐藏优先级。
  3. **反选作用范围**：`FilterBar` 的「反选（Invert）」复选框**仅对 `FilterBar` 自身的 Label / Group ID 条件取反**，不对 `stats_filter` 取反，确保“点哪个统计项就看哪类对象”符合直觉。
  4. **清除按钮联动**：只要 `FilterBar` 或 `stats_filter` 任一处于激活状态，顶部 `FilterBar` 的「清除（Clear Filters）」按钮即为启用可点击状态；点击「清除」**同时清空 `FilterBar` 和 `stats_filter`**。
  5. **切图自动重置**：切换图片或重新加载文件（`load_file` / `reset_state`）时，**自动清空 `stats_filter`**，防止上一张图的单图异常排查条件残留到下一张图造成漏标错觉。
- **`shape_filter.py` 代码改动面**：
  - 扩展 `anylabeling/views/labeling/shape_filter.py` 中的 `has_active_filter()` 与 `resolve_shape_display()`，新增可选统计筛选参数（支持按 `shape_type` 以及 `ungrouped` 未分组匹配），保持纯函数可单测性。

### 2.3 实时刷新时机与防抖策略
- **触发刷新的操作**：切图加载完成、新增标注、删除标注、粘贴/复制/合并标注、修改对象 `label` / `group_id` / `shape_type`、撤销/重做（Undo/Redo）、`FilterBar` 或 `stats_filter` 状态变化、标签面板或对象列表显隐切换。
- **不触发刷新的操作**：画布平移缩放、悬停高亮、纯几何编辑（移动框或拖拽顶点但未改变 `label` / `group_id` / `shape_type` / 显隐状态）。
- **合并与防抖**：统一经单次定时器合并同一事件循环内的批量信号（常规 `0 ms` 事件队列合并；当单图 `len(canvas.shapes) > 500` 时自动切为 `50 ms` 节流窗口），确保批量粘贴/删除大对象集时不阻塞主线程。

---

## 3. 第 3 轮锁稿：框选统计内移与单双屏边界

- **Hub 弹出态（分离窗口打开时）**：
  - Hub 自身底部 `status_bar` **移除** `selection_stats_status` 永久标签，右下角不再显示框选统计；
  - 主窗口底部 `statusBar()` 整体保持隐藏（延续既有弹出态行为）；
  - `LabelingWidget._update_selection_stats()` 将当前选区统计推送至 Hub 内部的「当前选区统计」专属面板，并同步更新 Hub 常驻摘要条中的 `已选 N` 计数。
- **展示字段与排序**：
  - 「当前选区统计」面板仅展示 **已选对象总数 + 全部选中类别及其数量**（彻底取消 6 类截断限制）；
  - 类别排序规则与第 2 轮单图统计一致：**按选中数量降序**，同数量按 `(label.casefold(), label)` 排序；空 label 归入 `(未命名)` / `(Unlabeled)`。
- **空选态固定占位**：
  - 当 `selected_shapes` 为空（含切图清空选区）时，「当前选区统计」面板保留固定容器区域并显示占位文案 `未选中对象`（`No objects selected`），不折叠隐藏，避免框选与取消选择时引起上方单图统计区域上下跳动。
- **单屏默认态（Hub 未弹出 / 关闭归还后）**：
  - 主窗口未弹出 Hub（或关闭 Hub 归还面板后），恢复主窗口底部 `statusBar()` 显示，主窗口右下角 `selection_stats_status` **保持现有 6 类摘要 + 完整 Tooltip 行为完全不变**。

---

## 4. 第 4 轮锁稿：宽窄自适应窗口布局重设计

### 4.1 窗口整体分区架构

```text
┌─ 信息与筛选中心 / Info & Filter Hub（默认 1150 × 720 逻辑像素）──────────────┐
│ [常驻筛选栏] Label▾  Group ID▾  显示▾  ☐反选  [清除]  列数▾   [📊 数据集总览] │
│ [常驻摘要条] 对象 12/28 · 3类 · 6组 · 已选 9                                 │
├──────────────────────────────────────────────────────────────────────────────┤
│ [自适应主内容区]                                                             │
│  • 宽屏并排态（≥ 1020 px）：水平 QSplitter [左: 操作区 ~60% | 右: 统计区 ~40%]│
│  • 窄窗页签态（≤ 980 px） ：QTabWidget 页签 [ 操作 (默认) | 统计 ]           │
├──────────────────────────────────────────────────────────────────────────────┤
│ [常驻底部状态栏] 镜像显示原主窗口 statusBar() 状态提示消息                   │
└──────────────────────────────────────────────────────────────────────────────┘
```

- **否决方案记录**：明确不采用“顶部折叠抽屉”、“统计拆成第三个独立窗口”以及“`QMainWindow + QDockWidget` 自由拼图”。
- **常驻区职责**：
  1. **筛选栏**：在现有 `FilterBar` 右侧新增「数据集总览」按钮，与主菜单 `View -> Overview` 触发同一非模态总览窗口实例（已打开则 `raise_() + activateWindow()` 置顶聚焦）。
  2. **摘要条**：单行常驻展示 `对象 {总数 或 可见/总数} · {C}类 · {G}组 · 已选 {S}`，在窄窗停留在「操作」页签时仍能即时监控类别数、组数异常与选区计数。
  3. **底部状态栏**：仅镜像主窗口状态消息，不承载框选统计。
- **操作区**：完整沿用现有 `1 列 / 2 列 / 3 列` 嵌套 `QSplitter` 托管原生右侧栏全部面板（`thumbnail`、`attributes`、`flags`、`description`、`labels`、`objects`、`files`），保证对象列表与文件列表获得完整纵向空间。
- **统计区**：垂直 `QSplitter`（或上下分区）放置第 2 轮「单图统计」与第 3 轮「当前选区统计」。

### 4.2 自适应切换回差、DPI 与分割条状态保护
- **像素单位与多屏 DPI**：所有尺寸与阈值判断均采用 Qt **逻辑像素（Device-Independent Pixels，即 `QWidget.width()`）**，天然兼容 Windows 100% / 125% / 150% / 200% 混合缩放双屏环境。
- **防抖回差（Hysteresis）**：为防止用户在阈值边缘拖拽窗口宽度时布局在并排与页签之间高频闪烁，设定 **40 px 回差带（980 px ~ 1020 px）**：
  - 当前处于「窄窗页签态」时，仅当 `width >= 1020` 时切换为「宽屏并排态」；
  - 当前处于「宽屏并排态」时，仅当 `width <= 980` 时退回「窄窗页签态」；
  - `981 <= width <= 1019` 区间内维持当前形态不变（首次初始化时以 `>= 1000` 判定初始形态）。
- **默认尺寸与小屏安全截断**：
  - 首次无历史几何记录时，默认目标尺寸设为 `1150 × 720`（逻辑像素）；
  - 通过 `_center_on_screen` 按当前屏幕 `availableGeometry()` 减去窗口边框余量做 `boundedTo()` 截断：若屏幕可用宽度不足（如 1024×768 或高倍率缩放小屏），窗口自动缩至可用尺寸并平稳落入「窄窗页签态」。
- **共用控件与 `QSplitter` 状态无损切换**：
  - 「操作区容器」与「统计区容器」全生命周期单实例复用，切换形态时仅在 `outer_splitter` 与 `QTabWidget` 之间迁移父容器，不销毁重建子控件，保留列表滚动条位置、筛选高亮及选中状态；
  - **状态保存顺序约束**：从「宽屏并排态」切向「窄窗页签态」**执行 reparent 之前**，必须先读取并缓存 `outer_splitter.saveState()`（默认初始比例 `6:4`）及操作区内各列 `QSplitter` 状态；在「窄窗页签态」关闭窗口保存配置时，写回该份缓存的 `outer_splitter` 有效状态而非隐藏态的零尺寸；切回「宽屏并排态」挂载完成后立即 `restoreState()` 恢复。
- **完整持久化键清单（`info_filter_hub/*`）**：
  - `info_filter_hub/open`（bool）
  - `info_filter_hub/geometry`（`QByteArray`）
  - `info_filter_hub/screen`（str）
  - `info_filter_hub/column_count`（int：`1 | 2 | 3`）
  - `info_filter_hub/splitter_state/<column_count>/horizontal` 及 `vertical_<i>`（`QByteArray`）
  - `info_filter_hub/outer_splitter`（`QByteArray`，新增：宽屏并排左右比例）
  - `info_filter_hub/active_tab`（int，新增：窄窗页签态当前激活页签 `0=操作, 1=统计`，默认 `0`）

---

## 5. 第 5 轮锁稿：数据集统计总览（`OverviewDialog`）强化

### 5.1 架构升级：非模态窗口 + 后台扫描 + Model/View 大表架构
- **非模态单例化**：由原 `self.exec()` 模态阻塞弹窗改为依附主窗口的**非模态独立顶层窗口**（`Qt.WindowType.Window`，`show()` 打开），允许双屏并排边查异常边在主画布修改标注；重复点击菜单或 Hub 按钮时复用并激活已有窗口。
- **后台异步扫描与取消（衔接 [CUSTOM-001](../docs/custom_changes/2026-10-29-dataset-scan-progress.md) 设计）**：
  - 新增独立扫描模块（如 `anylabeling/views/labeling/utils/dataset_scan.py`），在工作线程（`QThread` / worker）中读取并解析当前文件列表对应的 JSON 标注文件；
  - 窗口先行弹出，内部展示进度条（`已扫描 X / N (P%)`）与「取消」按钮，按 `50~100 ms` 节流推送进度，绝不阻塞主界面事件循环；
  - 支持协作式取消、请求代次号（丢弃过期任务结果）、区分“无标注文件（0 对象）”与“JSON 损坏/读取失败（单独提示异常文件数，存在读取错误时标记结果不完整）”。
- **单次扫描内存缓存与 `From ~ To` 策略**：
  - 打开窗口或点击「重新扫描」时，按当前主窗口 `file_list_widget` 快照一次性扫描全列表，在内存中构建结构化数据集快照；
  - 修改 `From ~ To` 范围并点击 `Go`、切换三个视图页签、修改筛选条件或排序时，**全部直接在内存快照上过滤与聚合计算**，不重复触发磁盘 I/O；
  - 顶部提供 **「重新扫描」**（重读全列表磁盘 JSON）与 **「刷新当前图」**（仅重读或同步主窗口当前图片最新标注并增量更新内存快照中的该图条目）两个显式刷新动作。
- **Model/View 表格架构**：
  - 废弃原 `QTableWidget` + 字符串单元格方案，全面改用 **`QTableView` + 自定义 `QAbstractTableModel` + `QSortFilterProxyModel`**；
  - 所有计数列通过自定义 `SORT_ROLE` 返回原生 `int / float` 进行真实数值升序/降序排序，支撑十万级 `Shape` 行流畅展示与毫秒级排序。

### 5.2 三视角页签结构与列定义
将原切换按钮升级为三页签 `QTabWidget`：**`图片统计 (Images)` | `类别统计 (Labels)` | `对象明细 (Objects)`**。

1. **图片统计 (Images)** —— 每行对应文件列表中的 1 张图片：
   - **基础列**：`序号`（1-based，对应文件列表位置）、`文件名`、`对象总数`、`类别种类数`、`形状种类数`、`Group 组数`（非空去重）、`Difficult 数`；
   - **动态扩展列（加前缀防重名）**：紧随基础列展开数据集中出现的全部类别列与形状列，列名统一加类型前缀——中文 `类别: <label>` 与 `形状: <shape_type>`（英文 `Label: <label>` 与 `Type: <shape_type>`），防止标签本身命名为 `rectangle` 等词时与形状列重名；
   - **列交互**：不设列显隐开关；关闭全表 `Stretch` 强制压缩，采用合理列宽 + **水平滚动条**，并开启 `horizontalHeader().setSectionsMovable(True)` 支持用户**鼠标拖拽表头自由调整列顺序**。
2. **类别统计 (Labels)** —— 保留并增强原 `Label × ShapeType + Total` 汇总矩阵（含底部 `Total` 汇总行），数值列支持排序。
3. **对象明细 (Objects)** —— 展示范围内每个标注对象的明细行（`序号/文件`、`Label`、`Type`、`Group ID`、`Difficult`、`Score`、`Linking`、`Description`、`Flags`、`Points`），保留 `Difficult` 行高亮提示。

### 5.3 各视角筛选条件与下钻联动细则

#### A. 图片统计视角（Images）筛选条（精准覆盖三大审核打法）
1. **文件名搜索**：子串匹配（大小写不敏感）。
2. **对象总数区间（对应打法 1：查重检/漏检极值）**：`最小值 (Min)` 与 `最大值 (Max)` 数值输入框（留空表示不设下限/上限），附 `仅看空图（对象数 = 0）` 快捷勾选。
3. **类别异常与过滤（对应打法 2：查越界类别）**：
   - `类别种类数 > N` 阈值过滤（可选启用）；
   - **类别集合过滤（多选下拉 + 模式切换）**：支持两种模式——
     - **「白名单查越界模式」**：勾选允许出现的类别集合后，筛出**含有至少 1 个白名单之外类别**的图片；
     - **「常规包含模式」**：筛出包含所选任意类别的图片。
4. **形状异常与过滤（对应打法 3：查混入非法形状）**：
   - **`shape_type` 集合过滤（多选下拉 + 模式切换）**：同样支持**「允许集合查越界模式」**（如勾选 `rectangle, point`，立即筛出所有混入 `polygon` 等集合外形状的图片）与**「常规包含模式」**。

#### B. 对象明细视角（Objects）筛选条
1. **关键词搜索**：匹配文件名或 `Description` 文本。
2. **类别多选过滤**：支持「正向匹配所选类别」与「反向筛出不在允许白名单内的越界对象」。
3. **`shape_type` 多选过滤**：支持「正向匹配所选形状」与「反向筛出不在允许集合内的异常形状对象」。
4. **`Group ID` 过滤**：`全部` / `未分组` / 指定组号。
5. **`Difficult` 过滤**：`全部` / `仅 Difficult` / `非 Difficult`。

#### C. 类别统计视角（Labels）双击下钻规则
- 双击 `类别统计` 表中任意非 `Total` 汇总行的计数单元格（且单元格数值 `> 0`）：
  - 自动切换至 **「对象明细 (Objects)」** 页签；
  - 自动重置对象明细页签的其他筛选条件，并将过滤条件设为正向匹配 `Label = 该行类别`；
  - 若双击的是具体 `shape_type` 列，则同时设 `shape_type = 该列形状`；若双击的是行末 `Total` 列，则 `shape_type` 保持为 `全部`。

### 5.4 选中跳转、批量定位、过期保护与导出规则
- **跳转触发方式（解决单行双击与多行批量选中冲突）**：
  - **不支持**键盘上下方向键自动切图跳转；
  - **单行快速跳转**：在「图片统计」或「对象明细」中**双击**某一行，立即跳转到对应图片（在「对象明细」中同时在画布与对象列表中选中该行对应的单个 `Shape`）；
  - **同图多行批量选中**：「对象明细」表启用 `ExtendedSelection`（支持 Ctrl / Shift 多选），工具栏提供 **「跳转并选中」按钮（并绑定表格焦点下的 `Enter / Return` 键）**——
    - 当选中的多行属于**同一张图片**时，加载该图并在画布与右侧对象列表中**一次性批量选中全部目标 `Shape`**；
    - 当选中的多行跨越多张不同图片时，弹出轻量提示「批量选中仅支持同一张图片内的多个对象」，不执行跳转。
- **未保存修改保护与缓存过期校验**：
  - 若目标图片与主窗口当前打开图片不同，调用 `load_file` 前必须执行主窗口既有 `may_continue()` 检查；若用户取消保存确认，则中止本次跳转；
  - 扫描建立对象索引时记录 `(xanylabeling_shape_id, shape_index, label, shape_type, points_signature)`。跳转至目标图后按三级策略定位 `canvas.shapes`：
    1. 优先精确匹配非空 `xanylabeling_shape_id`；
    2. 无 ID 时，校验 `canvas.shapes[shape_index]` 的 `label`、`shape_type` 与坐标签名是否一致；
    3. 若因用户在非模态期间增删了其他框导致序号偏移，在当前图 `canvas.shapes` 中按 `label + shape_type + 坐标容差` 查找唯一匹配项；
    4. 若目标对象已被删除或修改导致无法匹配，取消旧选区并弹出提示「目标对象已变更，请点击“刷新当前图”或“重新扫描”更新列表」，**严禁按过期序号静默选错对象**。
- **视口行为（保持缩放 + 可见性平移保障）**：
  - 跳转选中对象后，**保持画布当前缩放倍率不变（不自动放大或重置已打开图片的缩放比例）**；
  - 若选中的目标对象（或多选对象的联合包围盒）完全位于当前画布滚动视口之外，自动调节画布滚动条执行最小平移（`ensureVisible`），确保高亮选中的目标出现在可见区域内。
- **全量导出规则**：
  - 保留 `Export` 按钮的全量导出行为（不做“仅导出筛选结果”分支），导出 `export_data.zip` 时在原有 `label_infos.csv`、`shape_infos.csv`、`classes.txt` 基础上，新增打包 **`image_infos.csv`**（对应图片统计表全量数据）；导出写入过程采用临时文件完成后原子替换，扫描存在未解决读取错误时禁止按完整包导出。

---

## 6. 量化验收标准与测试覆盖要求

### 6.1 性能指标目标
- **主线 A（`Info & Filter Hub`）**：
  - 单图 `500` 个标注对象场景下，单次统计重算与面板刷新耗时 `< 16 ms`，连续框选与增删改无感知掉帧；
  - 窗口宽度跨越 `980 px / 1020 px` 拖拽时，布局切换单次完成且在回差区间内零往复抖动。
- **主线 B（`OverviewDialog` 强化）**：
  - 规模基准：参考仓库实测的 `10,000+` 张图片、`150,000+` 个对象数据集（见 [CUSTOM-001](../docs/custom_changes/2026-10-29-dataset-scan-progress.md)）；
  - 窗口首次可见时间 `< 100 ms`；后台扫描期间主窗口与总览窗口 GUI 事件心跳最大间隔 `< 200 ms`，点击取消后线程安全退出无崩溃/残留；
  - 内存缓存建立后，切换三页签、修改 `From ~ To`、执行表头数值排序或筛选条件变更的界面响应时间 `< 200 ms`。

### 6.2 自动化与人工测试范围
- **离屏单元测试（`QT_QPA_PLATFORM=offscreen`，使用 `.tmp/` 隔离配置）**：
  - 同步更新第 1 节列出的 3 个既有测试文件；
  - 新增单图统计纯函数与 UI 测试（覆盖空图、空标签、非空 `group_id` 计数无空组、`shape_type` 动态列、>500 对象节流）；
  - 新增 `shape_filter.py` 组合规则测试（覆盖 `stats_filter` 与 `FilterBar` 的 AND 叠加、反选隔离、清除联动、切图清空）；
  - 新增 Hub 自适应布局测试（覆盖 `980/1020` 回差、小屏截断、`outer_splitter` 跨形态比例保存恢复、弹出/归还选区统计分流）；
  - 新增总览扫描与模型测试（覆盖后台取消、损坏 JSON 容错、三视角数值排序、白名单越界筛选、类别双击下钻、同图多选批量选中、缓存过期防误选、视口外平移可见、`image_infos.csv` 导出）。
- **人工实测验收**：
  - Windows 双屏不同缩放比例下的 Hub 跨屏恢复、宽度拖拽自适应切换及统计点击筛选体验；
  - 真实复杂预标注数据集下用总览执行三大审核打法（极值查重漏检、白名单查越界类别、集合查非法形状）并双击/多选回跳画布修正保存再增量刷新的完整闭环。

---

## 7. OpenSpec 三批次拆分与实施路线

为控制单次变更规模、保证每批可独立提交验证与回退，按以下顺序拆分为 **3 个独立 OpenSpec 变更**：

| 批次 | 拟定 OpenSpec 变更目录名 | 覆盖范围 | 依赖关系 |
| --- | --- | --- | --- |
| **批次 1** | `openspec/changes/refactor-info-filter-hub/` | **主线 A 全量（第 1~4 轮）**：更名为 `Info & Filter Hub` / `信息与筛选中心`、`info_filter_hub/*` 配置键、单图统计与点击筛选（含 `shape_filter.py` 扩展）、框选统计内移、常驻摘要条与总览入口按钮、980/1020 宽窄自适应布局 | 独立无前置阻塞，可独立交付 |
| **批次 2** | `openspec/changes/upgrade-overview-multiview-filter/` | **主线 B 底座与筛选（5A + 5B + 后台扫描/非模态底座）**：通用后台异步扫描与进度取消、非模态窗口与内存快照缓存、`QTableView + Model + Proxy` 重构、三视角页签（含图片统计动态前缀列与表头拖拽）、三大打法筛选条与类别双击下钻、`From~To` 内存过滤、全量导出含 `image_infos.csv` | 与批次 1 并行解耦，一次性搭好非模态+异步模型底座避免返工 |
| **批次 3** | `openspec/changes/add-overview-jump-and-selection/` | **主线 B 交互闭环（5C 跳转选中与增量同步）**：双击单行跳转选中、同图多行 `Enter`/按钮批量选中、`may_continue` 未保存保护、三级对象匹配与过期变更提示、单图增量刷新（「刷新当前图」）、保持缩放下的视口外平移可见保障 | 依赖批次 2 的非模态窗口与内存索引模型 |
