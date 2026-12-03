# CUSTOM-144：数据集统计总览三视角重构、后台可取消扫描与多维异常筛选

- 状态：已验证（OpenSpec 17/17）
- 功能分类：原功能修改 + 新增本地能力（吸收 `CUSTOM-001` 统计总览后台扫描方案）
- 创建日期、最后更新日期：2026-12-03（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1；自 `c027d79d` 建立工作分支 `codex/4.2.1/upgrade-overview-multiview-filter`，计划集成目标为 `codex/4.2.1-baseline-organization`。
- 实现提交：`2eaede62` 扫描与快照、`b811bf79` 模型与筛选、`beb2a423` 窗口与资源。远端推送、PR 和合入待授权。
- 工作区已有修改、前置依赖：
  - 衔接 `CUSTOM-001`（数据集标签扫描进度诊断方案）与 `CUSTOM-002`（分阶段标注加载）；与 `CUSTOM-143`（`Info & Filter Hub`）并行解耦。

## 问题与目标

- **背景与原行为**：原生 `OverviewDialog` 为模态阻塞弹窗（`self.exec()`），仅有 `Label / Shape` 两视角，主线程同步读取 JSON 且切视角/改范围重复读盘，无表头数值排序与筛选能力，面对复杂预标注数据集无法从图片维度筛查重检/漏检极值、越界类别与非法形状。
- **目标行为**（对应总体蓝图 [2026-12-03-info-filter-hub-and-overview-design.md](../../openspec/2026-12-03-info-filter-hub-and-overview-design.md) 批次 2）：
  1. 升级为非模态独立窗口（单实例复用），先行显示窗口并在后台工作线程异步扫描 JSON（节流进度、可取消、区分空图与损坏 JSON、关窗安全回收线程）。
  2. 一次全列表扫描构建内存快照缓存，切换页签、排序筛选与修改 `From ~ To` 范围点击 `Go` 均直接在内存计算，提供显式「重新扫描」入口。
  3. 改用 `QTableView + QAbstractTableModel + QSortFilterProxyModel` 提供 `图片统计 | 类别统计 | 对象明细` 三页签，支持原生数值排序；「图片统计」包含 7 个基础列 + `类别: <label>` / `形状: <shape_type>` 前缀动态扩展列，启用横向滚动与表头拖拽调序（不设列显隐开关）。
  4. 提供覆盖三大审核打法的筛选条（对象数区间 `Min~Max` + 仅空图、`类别数 > N`、类别/形状「包含所选」与「仅允许白名单查越界」双模式等）及「类别统计」单元格双击下钻至「对象明细」。
  5. 保留 `Export` 全量导出语义，以临时文件原子方式在 `export_data.zip` 中新增打包 `image_infos.csv`（扫描未完成或存在读取错误时阻止冒充完整包导出）。
- **非目标范围**：跳转后的画布单个/批量 `Shape` 精准选中、过期防误选、「刷新当前图」单图增量更新与视口外平移保障归属紧随其后的 `CUSTOM-145`（批次 3）。

## 修改位置与方法

| 文件 / 函数 | 原行为 | 实施后的行为 | 迁移注意事项 |
| --- | --- | --- | --- |
| `anylabeling/views/labeling/utils/dataset_scan.py` | 无 | 后台 `QThread` 只读扫描器、不可变 `DatasetScanSnapshot`、对象身份签名采集与 `From ~ To` 内存切片重聚合 | 关闭总览时作废请求，线程完成后回收 |
| `anylabeling/views/labeling/widgets/overview_models.py`、`overview_filters.py` | 无 | 三视角 `QAbstractTableModel` 与 `QSortFilterProxyModel`、数值排序、`Total` 末行锚定与双模越界过滤 | 排序和筛选直接访问缓存行 |
| `anylabeling/views/labeling/widgets/overview_dialog.py` | 模态同步 `QTableWidget` 二视角弹窗 | 非模态三页签窗口、进度取消条、各视角筛选栏、类别双击下钻、含 `image_infos.csv` 的原子导出 | 兼容分阶段目录加载未完成时的等待逻辑 |
| `anylabeling/views/labeling/label_widget.py` | `OverviewDialog(parent=self)` 每次新建模态实例 | 单实例非模态激活复用、切目录过期提示与主窗口退出清理 | 最小薄接入 |
| `anylabeling/resources/translations/zh_CN.ts` 及编译资源 | 仅基础 `Overview / Shape / Label / Export` 词条 | 补齐三视角、动态列前缀、白名单越界筛选与扫描状态翻译并重编资源 | 使用 `scripts/compile_languages.py` |

详细提案、架构决策、验收规格与 17 项任务清单见 OpenSpec 变更：[proposal.md](../../openspec/changes/upgrade-overview-multiview-filter/proposal.md) · [design.md](../../openspec/changes/upgrade-overview-multiview-filter/design.md) · [spec.md](../../openspec/changes/upgrade-overview-multiview-filter/specs/overview-multiview-filter/spec.md) · [tasks.md](../../openspec/changes/upgrade-overview-multiview-filter/tasks.md)。

## 兼容与数据影响

- **标注文件格式**：纯只读扫描，不修改任何标注 JSON。
- **导出格式**：`export_data.zip` 在保留 `label_infos.csv`、`shape_infos.csv`、`classes.txt` 基础上新增 `image_infos.csv`。
- **线程安全**：协作取消 + 保活回收队列，避免 `QThread` 运行期销毁异常。

## 验证

- 13 项扫描、模型和总览专项测试通过，分阶段目录与信息筛选中心的 43 项相邻用例通过。
- `tests/test_labeling/` 和 `tests/test_widgets/` 对照起点零新增失败，当前分支 455 项通过、12 项既有失败。回归排除 `test_toolbar_layout.py` 和 `test_pointcloud/`。
- 万图十万对象实测首次绘制 58.02 ms，扫描期心跳最大间隔 114.99 ms，缓存操作最大 180.09 ms。[验证记录](../../reports/overview_multiview_20261203/REPORT.md)
- `black --check`、OpenSpec 严格校验通过，`flake8` 零新增告警。生成的 733 个 Qt 资源中只有简体中文翻译内容变化。

## 迁移与回退

- 按后台扫描与快照、模型与筛选、非模态窗口和资源、回归与台账四批提交，回退时按逆序操作。

## 后续修订

| 日期 | 原因 | 实际改动 / 提交 | 验证结果 |
| --- | --- | --- | --- |
| 2026-12-03 | 按总体设计蓝图建立批次 2 OpenSpec 变更（未实施代码） | 新增 `openspec/changes/upgrade-overview-multiview-filter/`、本记录及台账登记 | `openspec validate upgrade-overview-multiview-filter --strict` 通过；未实施业务代码 |
| 2026-12-03 | 实施三视角统计总览并完成验证 | `2eaede62`、`b811bf79`、`beb2a423` | 13 项专项和 43 项相邻测试通过，目录回归零新增失败，万图十万对象实测达标 |
