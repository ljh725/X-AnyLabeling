## Context

本变更是总体设计蓝图 [2026-12-03-info-filter-hub-and-overview-design.md](../../2026-12-03-info-filter-hub-and-overview-design.md) 的**批次 2（覆盖第 5 轮中的后台扫描/非模态底座 + 5A 三视角 + 5B 筛选排序与导出）**，同时吸收了 [CUSTOM-001](../../../docs/custom_changes/2026-10-29-dataset-scan-progress.md) 针对 1.4 万张图片实测诊断出的 I/O 阻塞治理方案。

现有 `OverviewDialog` 在 `__init__ -> init_ui -> populate_table -> get_label_infos` 中直接在主线程遍历 JSON 并调用 `self.exec()`，且切换 `Label/Shape` 或修改 `From ~ To` 均重新读盘。若先在模态同步架构上堆叠三视角与筛选，再在下一批改非模态与异步扫描会导致二次推翻重写，因此本批次一次性确立**“非模态窗口 + 后台扫描不可变快照 + Model/Proxy 内存视图”**底座，并为批次 3 预留完整的对象定位元数据（`xanylabeling_shape_id`、`shape_index`、坐标签名）。

## Goals / Non-Goals

### Goals
- 实现先弹窗（`< 100 ms`）、后台线程扫描 JSON、节流进度展示与随时可安全取消的非模态 `OverviewDialog`。
- 建立一次全列表扫描产出结构化内存快照的缓存机制，使三页签切换、`From ~ To` 范围调整、数值排序与多条件筛选全部在内存完成（万图规模响应 `< 200 ms`）。
- 基于 `QTableView + QAbstractTableModel + QSortFilterProxyModel` 提供 `图片统计 | 类别统计 | 对象明细` 三视角，支持图片视角动态前缀扩展列与表头拖拽调序。
- 完整落地三大审核打法筛选控件（对象数区间查极值、允许类别白名单查越界、允许形状集合查非法形状）及类别视角单元格双击下钻。
- 在全量导出 `export_data.zip` 中原子新增 `image_infos.csv`，并阻止取消或存在读取错误的不完整快照冒充全量导出。

### Non-Goals
- 不在本批次实现跳转后的画布对象自动选中、多行批量选中、缓存过期对比提示、「刷新当前图」单图增量同步与视口平移（均留至批次 3 `add-overview-jump-and-selection`）。
- 不做列显隐配置弹窗，也不做按筛选子集导出。

## Decisions

### 1. 后台扫描快照与分阶段目录加载协同（`dataset_scan.py`）
- **决策**：
  - 任务输入为纯 Python 不可变快照：`ScanRequest(request_id, image_files: tuple[str, ...], output_dir: str | None, supported_shapes: tuple[str, ...])`；工作线程严禁触碰任何 `QWidget` 或父窗口可变属性。
  - 若主窗口目录分阶段加载（`staged_annotation_loading`）尚未回填完毕，总览窗口先展示「正在准备文件列表...」，待当前目录/搜索代次文件列表稳定后再提取完整有序快照启动 worker；若等待期间主窗口切换了目录，则作废旧请求。
  - 每张图片解析产出 `ImageScanRecord`：
    - `index_1based`、`image_path`、`display_filename`、`has_json: bool`、`error: str | None`；
    - `total_shapes`、`unique_labels: frozenset[str]`、`unique_shape_types: frozenset[str]`、`valid_group_ids: frozenset[str]`、`difficult_count`、`label_counts: dict[str, int]`、`shape_type_counts: dict[str, int]`；
    - `shapes: tuple[ShapeScanRecord, ...]`：每项含 `(image_index_1based, image_path, display_filename, shape_index, shape_id, label, shape_type, group_id, difficult, score, description, flags_str, kie_linking_str, points_str, points_bbox, points_signature)`——其中 `shape_id`、`shape_index`、`points_bbox` 与 `points_signature` 在本批次一并采集，供批次 3 零返工直接用于精准跳转选中与视口可见平移。
  - **进度与取消语义**：每处理完 1 张图片（含无 JSON 空图与损坏 JSON）推进计数，按 `80 ms` 节流向主线程发送 `(request_id, scanned_count, total_count, error_count)`；长 `shapes` 循环内每 256 个对象检查一次 `cancel_event.is_set()`。关窗或重新扫描时置位 `cancel_event`，将运行中 `QThread` 移入窗口/管理器保活集合等待 `finished` 信号后再 `deleteLater()`，彻底杜绝销毁运行中线程崩溃。

### 2. 单次全列表缓存与 `From ~ To` 内存切片重聚合
- **决策**：扫描始终针对当前 `image_file_list` 全量 `1..N` 执行一次并缓存 `DatasetScanSnapshot`。当用户修改 `From ~ To` 点击 `Go` 时，仅取 `records[from_idx - 1 : to_idx]` 在内存中重新汇总「类别统计矩阵」并更新「图片统计 / 对象明细」模型的有效切片，耗时在毫秒级，无需再次读取磁盘；仅点击「重新扫描」时才发起新一轮后台磁盘扫描。

### 3. `QTableView + Model + Proxy` 与动态前缀列防撞设计
- **决策**：
  - 定义统一排序角色 `NUMERIC_SORT_ROLE = Qt.ItemDataRole.UserRole + 1`：所有整数/浮点计数列返回原生 `int/float`，字符串列返回 `str.casefold()`，挂载自定义 `QSortFilterProxyModel`（`setSortRole(NUMERIC_SORT_ROLE)`）。
  - **图片统计模型列布局**：
    - 固定前 7 列：`序号`、`文件名`、`对象总数`、`类别种类数`、`形状种类数`、`Group 组数`、`Difficult 数`；
    - 动态类别列：按当前切片出现过的排序类别生成，表头格式为 `self.tr("Label: %s") % label`（中文 `类别: <label>`）；
    - 动态形状列：按 `supported_shapes` 中实际出现的形状（或配置顺序）生成，表头格式为 `self.tr("Type: %s") % shape_type`（中文 `形状: <shape_type>`），从根源消除标签命名为 `"rectangle"` 等词时的表头歧义；
    - 表头配置：`horizontalHeader().setSectionsMovable(True)` 允许用户自由拖拽列顺序；禁用 `ResizeMode.Stretch` 全局压缩，采用首屏合理初始宽度（`Interactive`）配合横向滚动条浏览宽表。
  - **类别统计模型底行固定**：`Total` 汇总行在排序时固定保持在表格末行（自定义 `QSortFilterProxyModel.lessThan` 识别汇总行标志始终排最后，不随升/降序混入普通类别行中间）。

### 4. 三大审核打法白名单/正向双模筛选器
- **决策**：图片视角与对象视角的「类别多选」和「形状多选」采用统一的 **双模式多选按钮组件（`MultiSelectFilterControl`）**，内置模式切换：
  - **模式 1：包含所选（Include Selected，常规正向过滤）**——未勾选任何项表示不过滤；勾选集合 $S$ 后，保留匹配 $S$ 的对象（图片视角为至少含 1 个属于 $S$ 的对象）；
  - **模式 2：仅允许白名单，筛查越界（Outside Whitelist，异常排查模式）**——用户勾选允许集合 $W$（如允许类别 `{person, car}` 或允许形状 `{rectangle, point}`）：
    - 在**图片视角**：筛出满足 `not image.unique_labels.issubset(W)`（即存在至少 1 个 $W$ 之外越界类别）或 `not image.unique_shape_types.issubset(W)` 的异常图片；
    - 在**对象视角**：直接筛出 `shape.label not in W` 或 `shape.shape_type not in W` 的具体越界对象行！
- **类别双击下钻**：在「类别统计」页签双击行 `r`（非 `Total` 行）、列 `c`（计数 `> 0`）时：调用 `objects_filter_bar.reset_all()`，将类别过滤设为「包含所选：`{row_label}`」，若列 `c` 对应具体 `shape_type` 则同时将形状过滤设为「包含所选：`{col_shape_type}`」（若列 `c` 为 `Total` 列则形状过滤保持不限），随后自动切换 `tab_widget.setCurrentIndex(TAB_OBJECTS)`。

### 5. 全量原子导出与完整性门禁
- **决策**：
  - 当正在扫描尚未完成，或本次扫描存在 `error_count > 0`（损坏 JSON / 权限读取失败）时，禁用按完整结果导出（或明确提示先修复读取失败文件并重新扫描），防止把半截或漏文件的数据导出为看似完整的 `export_data.zip`。
  - 导出基于全列表完整快照（`1..len(image_file_list)`）在临时目录/临时文件名下写入 `image_infos.csv`、`label_infos.csv`、`shape_infos.csv`、`classes.txt` 并构建 `.zip.tmp`，校验写入无误后原子替换目标 `export_data.zip` 并清理临时文件；导出期间保持非模态总览窗口不关闭。

## Risks / Trade-offs

- **风险 1：15 万+ `ShapeScanRecord` 常驻内存的占用过高**
  - *缓解*：`ShapeScanRecord` 使用 `@dataclass(slots=True)`（或 `NamedTuple`），避免每条记录分配 Python `__dict__`；`points_str` 仅在表格 `data(DisplayRole)` 或导出 CSV 时按需格式化或紧凑存储，可将 20 万对象的内存峰值控制在数十 MB 量级。
- **风险 2：非模态总览打开期间，用户在主窗口打开了新目录导致 `image_file_list` 彻底改变**
  - *缓解*：监听主窗口目录/文件列表重置信号，在总览窗口顶部状态栏提示「文件列表已变更，请点击“重新扫描”更新」（或取消当前在途旧扫描），保证快照与提示自洽。
- **风险 3：表格 `Total` 汇总行在列排序时跑到第一行**
  - *缓解*：在 `LabelStatsProxyModel.lessThan` 中对标记为 `is_total_row` 的行根据当前 `sortOrder()` 强制返回固定布尔值，使其无论升序还是降序始终锚定在表格底部。
