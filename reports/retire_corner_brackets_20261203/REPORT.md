# 四角括号框退役验证

- 实现提交 `3dbf74aa71ce6e64b51478c4f79664b2d3440a7b`，对照起点 `23515fc8`。
- Windows，`x-anylabeling-cu12` 的 Python 3.12 与 PyQt6，`QT_QPA_PLATFORM=offscreen`。
- 当前实现与独立基线快照使用相同的测试目录和 pytest 参数。每次运行分别使用仓库 `.tmp` 下的测试目录和 QSettings INI。启用 `-vv -o faulthandler_timeout=30`，启动与专项回归的外层超时为 180 秒，目录回归为 420 秒。

## 启动和专项验收

- 启动 3 项通过，覆盖旧 QSettings 键、主窗口打开、悬停聚光灯双向同步与重启恢复，以及画布分数缩放与平移恢复。
- 专项 165 项及 4 个子用例通过。运行画布退隐绘制、矩形边迁移、独立工具栏、自定义图标、标签筛选五个测试文件。
- 像素断言覆盖未选中矩形在掩码关闭和开启时的四条边中点，以及筛选和悬停聚光灯两种退隐路径。旧四角括号键的值在关闭窗口后仍能读取。

## 目录与基线对照

| 范围 | `23515fc8` | `3dbf74aa` |
| --- | --- | --- |
| `tests/test_canvas` | 848 通过，83 个子用例通过 | 845 通过，83 个子用例通过 |
| `tests/test_labeling` | 351 通过，15 个子用例通过，9 项及 2 个子用例失败 | 351 通过，15 个子用例通过，9 项及 2 个子用例失败 |
| `tests/test_widgets` | 74 通过，2 个子用例通过，2 失败 | 75 通过，2 个子用例通过，2 失败 |

标注目录首次运行在两个版本上均触及 420 秒外层超时。保留两边在 `test_retired_review_data.py` 之前已完成的相同 279 项结果，并从该文件起按相同顺序补跑剩余 11 个文件。前段均为 273 项通过、6 项失败，后段均为 78 项及 15 个子用例通过、3 项及 2 个子用例失败。

两边复现相同的失败用例：

- `test_digit_rectangle_save.py` 的 `test_binding_precedes_preselected_class_without_popup`、`test_ordinary_creation_without_binding_uses_preselected_class` 与 `test_auto_labeling_special_mark_outranks_the_digit_binding`。
- `test_label_widget_attributes.py` 的 `test_batch_edit_resets_only_shapes_with_changed_labels` 与 `test_save_attributes_uses_standard_shape_serialization`，以及 `test_label_widget_metrics.py` 的 `test_window_title_includes_annotation_checked_status`。
- `test_upload_shape_attributes.py` 的 `test_valid_upload_rebuilds_open_attribute_panel` 及 `test_upload_preserves_auto_switch_signal_state` 的两个子用例。
- `test_video_classifier_workers.py` 的 `test_streamed_body_contains_complete_video_data` 与 `test_streaming_stops_when_cancelled`，均在 Windows 重新打开临时视频文件时出现 `PermissionError`。
- `test_canvas_adjustment.py` 的 `test_brightness_contrast_updates_are_throttled` 与 `test_defaults_and_tooltips_describe_adjustment_targets`。

本次新增失败为 0。离屏启动和各专项均通过，无配置写保护违例。

## 资源、静态检查与规格

- `scripts/compile_languages.py` 成功。Qt 资源内容按名称和解压后字节比较，245 项变为 244 项。删除的是 `:/images/images/toolbar/scan.svg`，共有资源中仅 `:/languages/translations/zh_CN.qm` 变化。逐条查询旧中文目录，仅 `LabelingWidget` 的 `Corner Brackets` 译文被删除。其他三种语言的已编译文件字节一致。
- 四个修改的产品 Python 文件通过 Black，两版 Flake8 均有 7 条诊断。六条原诊断原样保留，`Shape.paint` 的 C901 复杂度从 55 降至 54。
- `openspec validate --all --strict` 通过 40 项。密集视觉检查的未归档规格已剔除四角括号的渲染和入口要求，后续归档时仍需检查生成的主规格。

未覆盖仓库全量测试、CI 排除的 `test_toolbar_layout.py` 与 `test_pointcloud`、物理双屏与真实图片人工验收。运行日志位于本机 `.tmp/retire-corner-brackets-implementation/`。
