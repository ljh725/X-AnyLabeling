# 标签管理器初始化验证

对照起点为 `0d4d6b6f`。验证使用 Windows、Conda `x-anylabeling-cu12` 的 Python 3.12.12、pytest 9.0.3 和 PyQt6 offscreen。pytest 使用独立的 `.tmp/` 临时目录、`-vv -o faulthandler_timeout=30` 和外层进程硬超时。

| 范围 | 结果 |
| --- | --- |
| `tests/test_labeling/test_label_manager_responsive_init.py` | 6 项通过。真实 Qt 按钮点击覆盖扫描中途和最后一步；另验证正常初始化、缺少 JSON、空列表、异常清理和取消后跳过 `exec()`。 |
| `tests/test_labeling/test_label_manager_locks.py` 与 `tests/test_correction_metrics/test_taxonomy_wiring.py` | 10 项通过。 |
| `tests/test_labeling` | 整目录单次运行到达 270 秒上限，以分批结果补齐覆盖。按 pytest 收集的 343 个用例去重，337 项通过，6 项失败。另有 2 个子测试失败。 |
| Black 26.5.1 与 Flake8 7.3.0 | 改动范围的 `black --check` 通过。整文件 Black 差异均来自基线的 `label_dialog.py`。Flake8 的 10 条告警与基线相同，新测试文件无告警。 |
| OpenSpec | `openspec validate label-manager-responsive-init --strict` 通过。 |

目录回归的失败在起点工作树上复现，失败用例和子测试的集合一致。

| 测试模块 | 复现的失败 |
| --- | --- |
| `test_label_widget_attributes.py` | `test_batch_edit_resets_only_shapes_with_changed_labels` 的替身缺少 `copy`，`test_save_attributes_uses_standard_shape_serialization` 的替身缺少 `_metadata_generation`。 |
| `test_label_widget_metrics.py` | `test_window_title_includes_annotation_checked_status` 的预期标题使用 POSIX 路径。 |
| `test_upload_shape_attributes.py` | `test_valid_upload_rebuilds_open_attribute_panel` 和 `test_upload_preserves_auto_switch_signal_state` 的两个子测试。 |
| `test_video_classifier_workers.py` | `test_streamed_body_contains_complete_video_data` 和 `test_streaming_stops_when_cancelled` 在 Windows 上重开临时视频文件时报 `PermissionError`。 |

验证范围限于上述离屏用例。未运行真实数据集的桌面操作、仓库全量 pytest、`tests/test_widgets/test_toolbar_layout.py` 或 `tests/test_pointcloud`。
