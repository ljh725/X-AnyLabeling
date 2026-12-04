# 信息与筛选中心验证记录

验证环境为 Windows、Python 3.12 的 `x-anylabeling-cu12` 与离屏 PyQt6。测试启用配置写保护，配置、`QSettings` 和临时工作目录均位于 `.tmp/`。真实窗口用例使用 `-vv -o faulthandler_timeout=30`，外层进程设有硬超时。

## 静态检查与资源

- 五个变更源码通过 `black --check`。`flake8` 的 6 条告警与 `ab0e3a66` 的告警内容一致，新增告警为 0。
- `openspec validate refactor-info-filter-hub --strict` 通过。
- 使用仓库编译脚本重建翻译和资源，比较编译前后 733 个资源路径的 SHA-256。资源路径集合一致，只有 `:/languages/translations/zh_CN.qm` 的内容变化。

## 专项测试

`test_image_shape_stats.py`、`test_shape_filter.py`、`test_companion_bar.py`、`test_custom_feature_icons_and_toolbar.py` 和 `test_selection_category_stats_integration.py` 共通过 60 项测试和 292 项子测试。

## 受影响目录回归

范围为 `tests/test_widgets/`、`tests/test_labeling/` 和 `tests/test_canvas/`。排除 CI 排除项 `tests/test_widgets/test_toolbar_layout.py` 与 `tests/test_pointcloud/`。起点 `ab0e3a66` 通过 `git archive` 展开至仓库 `.tmp/` 下的独立目录，在同一 Python 环境执行。

| 版本 | 通过 | 失败 | 通过的子测试 |
| --- | ---: | ---: | ---: |
| `ab0e3a66` | 1216 | 68 | 134 |
| `56b3d489` | 1230 | 69 | 422 |

按失败用例及子测试参数对照，目录运行结果只差 `test_brightness_contrast_updates_are_throttled`。该用例在首次起点目录运行中失败，随后起点与当前分支分别隔离复跑两次，四次均在 `QTest.qWait()` 后收到 0 次信号，触发同一断言。其余 68 项失败在起点和当前分支均复现。本次零新增失败。

## 500 对象刷新

输入包含 500 个对象、25 个类别、5 种形状和 333 个有效组。每轮修改一个对象的类别与组号，触发矩阵和分组列表更新。使用 `perf_counter_ns()` 计时，每种测量预热 5 轮后计 50 轮。

| 测量范围 | 中位数 | P95 | 最大值 |
| --- | ---: | ---: | ---: |
| 离屏主窗口的 `LabelingWidget._refresh_hub_stats()` 回调 | 3.33 ms | 5.28 ms | 5.59 ms |
| 同一主窗口回调及随后的 Qt 事件与绘制 | 8.41 ms | 16.74 ms | 22.86 ms |
| 独立 430 × 540 统计面板的计算、更新和 Qt 事件处理 | 12.46 ms | 14.92 ms | 16.91 ms |

统计刷新回调的 50 次测量均低于 16 ms。含完整 Qt 事件与绘制的测量有样本超过 16 ms。

## 人工验收

真实窗口拖拽、双屏定位和统计点击体验由用户验收，见 [OpenSpec 任务 5.4](../../openspec/changes/refactor-info-filter-hub/tasks.md)。
