## Why

现有统计总览（`OverviewDialog`，`anylabeling/views/labeling/widgets/overview_dialog.py`）在面对复杂预标注数据集（满足“标签总数 > 500、单图平均对象 > 15、标签类别 > 2”任意两项）时存在四项核心短板：
1. **缺少“以图片为单位”的统计维度**：仅有全局 `Label` 汇总与扁平 `Shape` 明细两个切换视角，无法从图片粒度排查“对象数过多（疑似重复检出）/ 过少（疑似漏检）”、“单图类别数超标”或“单图混入异常形状”；
2. **无筛选、无真实数值排序**：基于 `QTableWidget` 逐格填充字符串，不支持表头数值排序，也无条件筛选栏；当标签或对象规模成千上万时只能被动浏览全表；
3. **主线程同步重扫与模态阻塞**：通过 `self.exec()` 模态阻塞主画布，且打开窗口、切换 `Label/Shape` 视角、修改 `From ~ To` 范围及导出 CSV 均在 GUI 主线程重复读取磁盘全部 JSON（实测万张共享盘图片阻塞超 140 秒，见 `CUSTOM-001`）；
4. **全量导出缺少图片维度汇总**：现有 `export_data.zip` 仅包含 `label_infos.csv`、`shape_infos.csv` 与 `classes.txt`，缺少图片级统计表。

## What Changes

- **非模态单例窗口与后台异步扫描底座**：
  - 将 `OverviewDialog` 由 `self.exec()` 模态对话框升级为依附主窗口的**非模态独立顶层窗口**（`Qt.WindowType.Window`），重复触发 `View -> Overview` 或 `Info & Filter Hub` 总览按钮时激活复用同一窗口实例；
  - 新增后台扫描模块 `anylabeling/views/labeling/utils/dataset_scan.py`（`QThread` / worker、请求代次隔离、`50~100 ms` 节流进度、协作取消、关窗安全退出），窗口先行显示并在内部展示扫描进度与取消按钮，区分“缺失 JSON = 0 对象空标注图”与“JSON 损坏/读取失败（单独计数并禁止按完整结果导出）”，并兼容目录分阶段异步加载（等待完整文件列表就绪后再冻结快照）；
  - 打开窗口或点击新增的「重新扫描」按钮时一次性扫描全列表构建内存数据集快照；切换页签、修改筛选条件、点击排序或调整 `From ~ To` 范围点击 `Go` 时**全部基于内存快照毫秒级重算**，不再重复触发磁盘 I/O。
- **`QTableView + Model/Proxy` 大表架构与三视角页签**：
  - 废除 `QTableWidget` 字符串单元格填充，改用 `QTableView + QAbstractTableModel + QSortFilterProxyModel`，所有计数列通过原生数值排序角色支持真实数字升序/降序排序；
  - 将二选一切换按钮升级为三个页签：**`图片统计 (Images)` | `类别统计 (Labels)` | `对象明细 (Objects)`**；
  - 新增 **「图片统计 (Images)」**：包含基础列（`序号`、`文件名`、`对象总数`、`类别种类数`、`形状种类数`、`Group 组数`、`Difficult 数`）+ 动态扩展列（加明确前缀 `类别: <label>` / `形状: <shape_type>`，英文 `Label: ...` / `Type: ...` 防重名），不设列显隐开关，启用水平滚动条与表头拖拽调序（`setSectionsMovable(True)`）。
- **三大审核打法完整筛选条与类别双击下钻**：
  - **图片统计筛选条**：文件名子串搜索、对象总数 `Min ~ Max` 区间 + `仅看空图（对象数 = 0）`、`类别种类数 > N`、类别多选过滤（支持「允许白名单查越界模式」与「常规包含模式」）、`shape_type` 多选过滤（支持「允许集合查越界模式」与「常规包含模式」）；
  - **对象明细筛选条**：文件名/描述关键词搜索、类别多选（正向匹配 / 白名单反向查越界）、`shape_type` 多选（正向匹配 / 允许集合反向查非法形状）、`Group ID`（全部 / 未分组 / 指定组号）、`Difficult`（全部 / 仅 Difficult / 非 Difficult）；
  - **类别统计双击下钻**：双击非汇总行的计数单元格（计数 `> 0`）自动切换至「对象明细」页签并填入对应 `Label`（及具体 `shape_type` 列对应的形状）正向筛选条件。
- **全量导出补齐图片统计 CSV**：
  - 保留 `Export` 按钮全量导出语义（不做“仅导出筛选结果”分支），在 `export_data.zip` 中除原有 `label_infos.csv`、`shape_infos.csv`、`classes.txt` 外新增打包 **`image_infos.csv`**，使用临时文件原子生成并在扫描不完整或取消时阻止生成半成品压缩包。

## Capabilities

### New Capabilities

- `overview-multiview-filter`：定义数据集统计总览的非模态窗口与后台可取消扫描底座、单次内存缓存与 `From ~ To` 内存过滤、三视角 `QTableView/Model` 表格（含图片统计动态前缀列与表头拖拽）、覆盖三大审核打法的多维筛选与数值排序、类别单元格双击下钻、以及含 `image_infos.csv` 的原子全量导出契约。

### Modified Capabilities

- 无（`openspec/specs/` 主规格目录中尚无统计总览相关主规格；本变更吸收并落地历史方案文档 `CUSTOM-001` 中关于统计总览后台扫描的设计）。

## Non-Goals

- 不在本批次实现对象明细跳转后在画布中精确匹配选中单个/批量 `Shape`、三级过期校验、「刷新当前图」单图增量同步及保持缩放视口平移保障（上述交互闭环归属紧随其后的**批次 3：`add-overview-jump-and-selection`**；本批次仅保留基础图片跳转能力与对象身份元数据采集）。
- 不在本批次修改标签管理器（`LabelModifyDialog`，其启动响应已在 `CUSTOM-134` 独立处理）或 Group ID 管理器。
- 不为图片统计扩展列增加列显隐开关，也不增加“仅导出当前筛选结果”选项。
- 不修改标注 JSON 格式或引入外部持久化数据库。

## Impact

- **生产代码**：
  - 新增后台扫描与快照模块：`anylabeling/views/labeling/utils/dataset_scan.py`（只读文件扫描 worker、图片/对象聚合数据结构、对象身份签名提取）
  - 新增总览表格模型与筛选代理：`anylabeling/views/labeling/widgets/overview_models.py`（或同模块拆分：`ImageStatsTableModel`、`LabelStatsTableModel`、`ShapeDetailsTableModel` 及各自 `QSortFilterProxyModel`）
  - 重构统计总览窗口：`anylabeling/views/labeling/widgets/overview_dialog.py`（非模态窗口、扫描进度/取消条、三页签 `QTabWidget`、各视角筛选栏、双击下钻、`From ~ To` 内存重算、含 `image_infos.csv` 的后台/安全导出）
  - 薄接入主窗口：`anylabeling/views/labeling/label_widget.py`（维护 `_overview_dialog` 非模态单实例复用、配合分阶段文件列表就绪检查及主窗口关闭时的线程安全清理）
- **翻译与资源**：`anylabeling/resources/translations/zh_CN.ts` 及通过 `scripts/compile_languages.py` 重新编译生成的资源产物（`resources.py` / `zh_CN.qm`）。
- **测试**：新增 `tests/test_labeling/test_dataset_scan.py` 与 `tests/test_widgets/test_overview_dialog.py`。
- **版本与分支基线**：
  - 规划基于总体设计蓝图 [2026-12-03-info-filter-hub-and-overview-design.md](../../2026-12-03-info-filter-hub-and-overview-design.md) 批次 2，代码实施时从已保存基线建立独立工作分支 `codex/4.2.1/upgrade-overview-multiview-filter`，计划合入目标为 `codex/4.2.1-baseline-organization`。
