## 1. 后台扫描组件与结构化快照模型（可独立验证批次 1）

- [x] 1.1 实施开工前从最新已保存节点建立独立工作分支 `codex/4.2.1/upgrade-overview-multiview-filter`，核对工作区无关未提交文件归属；使用 Serena `s.lsp` 复核 `OverviewDialog`、`LabelingWidget.overview`、`staged_annotation_loading` 及现有 `Popup` / 进度样式接口。
- [x] 1.2 新增 `anylabeling/views/labeling/utils/dataset_scan.py`，定义轻量化（`slots=True`）不可变数据结构 `ScanRequest`、`ShapeScanRecord`（含 `shape_id`、`shape_index`、`points_bbox`、`points_signature` 供批次 3 复用）、`ImageScanRecord`、`DatasetScanSnapshot` 及内存区间切片聚合纯函数（支持任意 `start_index..end_index` 毫秒级生成图片行、类别×形状矩阵与对象明细切片）。
- [x] 1.3 在 `dataset_scan.py` 实现基于 `QThread` / worker 的异步只读扫描器：支持请求代次号（丢弃过期结果）、`80 ms` 进度节流、每张图及长 `shapes` 循环内协作取消、区分“缺失 JSON（计为 0 对象空图）”与“损坏/不可读 JSON（累计错误并标记 `incomplete=True`）”，并提供线程退出前的保活回收器防止销毁运行中 `QThread`。
- [x] 1.4 新增 `tests/test_labeling/test_dataset_scan.py`，覆盖正常 JSON、自定义 `output_dir`、缺失 JSON 空图计入进度、损坏 JSON 容错标记、中途协作取消、过期代次丢弃、`From ~ To` 内存切片重聚合一致性及对象身份签名提取。

## 2. Model/Proxy 大表架构与三视角筛选组件（可独立验证批次 2）

- [ ] 2.1 新增 `anylabeling/views/labeling/widgets/overview_models.py`，实现 `ImageStatsTableModel`（7 个基础列 + `Label: <label>` / `Type: <shape_type>` 前缀动态扩展列）、`LabelStatsTableModel`（类别×形状矩阵 + 底部 `Total` 汇总行）与 `ShapeDetailsTableModel`（对象明细及 `Difficult` 高亮背景），统一提供 `NUMERIC_SORT_ROLE` 原生数值排序值。
- [ ] 2.2 在 `overview_models.py` 实现三视角对应的 `QSortFilterProxyModel` 子类：确保 `LabelStatsProxyModel` 在升/降序下始终将 `Total` 汇总行锚定在末尾；实现 `ImageStatsProxyModel`（文件名、`对象总数 Min~Max`、`仅空图`、`类别数 > N`、类别包含/白名单查越界双模、`shape_type` 包含/允许集合查越界双模）与 `ShapeDetailsProxyModel`（关键词、类别正向/白名单反向、`shape_type` 正向/集合反向、`Group ID`、`Difficult`）。
- [ ] 2.3 实现可复用的双模多选筛选控件（支持切换「包含所选」与「仅允许白名单（筛越界）」并清晰提示当前模式与选中项数）及各页签一键重置筛选动作。
- [ ] 2.4 在单元测试中验证三模型与代理：数值排序（`0, 2, 15, 68` 顺序正确）、标签名为 `"rectangle"` 时与形状列前缀无冲突、`Total` 行底端锚定、以及三大审核打法（极值区间、白名单越界类别、集合外非法形状）的正反向过滤结果准确性。

## 3. 非模态 OverviewDialog 重构、下钻、原子导出与主窗口接入（可运行批次 3）

- [ ] 3.1 重构 `anylabeling/views/labeling/widgets/overview_dialog.py`：移除 `self.exec()` 改为非模态独立顶层窗口（`Qt.WindowType.Window`），先行显示窗口并通过 `QTimer.singleShot(0, ...)` 启动后台扫描（若主窗口分阶段目录加载未完成则先等待列表就绪），内嵌进度条、状态提示与「取消 / 重新扫描」按钮，并在 `closeEvent` 中安全取消与回收在途扫描线程。
- [ ] 3.2 在 `overview_dialog.py` 组装 `图片统计 | 类别统计 | 对象明细` 三页签 `QTabWidget` 与各自 `QTableView`：为「图片统计」开启 `setSectionsMovable(True)` 表头列拖拽与水平滚动条；将 `From ~ To` + `Go` 改为直接基于当前内存快照过滤刷新；保留基础双击行加载对应图片能力。
- [ ] 3.3 实现「类别统计」非 `Total` 行正数单元格双击下钻至「对象明细」并自动填充 `Label`（及对应 `shape_type`）正向筛选条件的联动逻辑。
- [ ] 3.4 重构 `export_to_csv()`：扫描未完成或 `incomplete=True` 时阻止按完整包导出并提示原因；基于全列表快照（不受局部筛选或 `From ~ To` 裁剪）以临时文件原子生成包含 `image_infos.csv`、`label_infos.csv`、`shape_infos.csv`、`classes.txt` 的 `export_data.zip`，导出后保持非模态总览窗口不关闭。
- [ ] 3.5 在 `anylabeling/views/labeling/label_widget.py` 将 `overview()` 升级为非模态单实例管理（已打开则 `showNormal/raise_/activateWindow`；主窗口切换目录时通知已打开的总览窗口提示快照待重扫；主窗口退出时安全关闭总览窗口）。
- [ ] 3.6 在 `anylabeling/resources/translations/zh_CN.ts` 补齐三页签名称、`类别: %s` / `形状: %s` 动态列前缀、各筛选控件及白名单越界模式、扫描进度/取消/不完整提示等简体中文翻译，并在 `x-anylabeling-cu12` 环境运行 `scripts/compile_languages.py` 重编资源产物。

## 4. 隔离集成测试、性能基准与交付台账

- [ ] 4.1 新增 `tests/test_widgets/test_overview_dialog.py`，覆盖非模态单实例激活、先显窗后异步扫描与取消、损坏 JSON 阻止完整导出、三页签切换与 `From ~ To` 零重扫、列拖拽移动、三大打法筛选、类别单元格双击下钻、以及 `export_data.zip` 四文件完整性校验。
- [ ] 4.2 在 `x-anylabeling-cu12` 环境运行分级回归与性能测量（真窗口测试附 `-vv -o faulthandler_timeout=30` 及外层硬超时，严守 `.tmp/` 配置写保护）：验证专项全绿、受影响目录（`tests/test_labeling/`、`tests/test_widgets/`，排除 CI 排除项）对照起点零新增失败；在万图/十万对象合成或真实样本上实测验证首次显窗 `< 100 ms`、扫描期 GUI 心跳最大间隔 `< 200 ms`、缓存态切换/排序/筛选 `< 200 ms`，将实测数据归档至 `reports/`。
- [ ] 4.3 运行 `black --check`、`flake8`（零新增告警）与 `openspec validate upgrade-overview-multiview-filter --strict`；更新对应 `CUSTOM-144` 记录、`docs/custom_changes/README.md`、`openspec/PENDING_TASKS.md` 与 `docs/version-management/操作记录.md`，按最小可运行批次完成本地提交（远端推送、PR 与合入待用户明确授权）。
