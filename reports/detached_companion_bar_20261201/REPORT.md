# 独立工具栏验证

实施起点为 `31b67799`。离屏用例使用 Windows、Conda `x-anylabeling-cu12`、Python 3.12.12 和 pytest 9.0.3。各批使用独立的 `.tmp/` 配置和 QSettings 文件，启用 `-vv -o faulthandler_timeout=30` 和外层进程硬超时。

| 核对范围 | 结果 |
| --- | --- |
| `tests/test_widgets/test_companion_bar.py` | 9 项通过。覆盖面板迁移与归还、文件搜索和列表可见性、筛选状态、分割比例、状态消息、快捷键、重启及副屏缺失。 |
| `tests/test_canvas` | 770 项通过，另有 83 个子测试通过。 |
| 导航、显示、筛选、换图、控件及文件列表 | 180 项通过，2 项既有失败，另有 2 个子测试通过。范围包括 `test_navigation.py`、`test_label_visibility_mode.py`、`test_shape_filter.py`、`test_image_switch.py`、`tests/test_widgets` 及 `test_staged_output_window.py`。 |
| 扩展目录回归 | 收集 1189 项，单进程在 90% 达到 480 秒上限。超时前报告的 3 项失败在前序基线已有记录。 |
| 标注目录末段补跑 | 32 项通过，3 项既有用例失败，另有 2 个既有子测试失败。原工具栏测试文件的 14 项全部通过。 |
| Black | 改动的 4 个 Python 文件均通过 `black --check`。 |
| Flake8 | `label_widget.py` 有 8 条既有告警，逐项与起点源码对照一致。独立窗口模块、主窗口接入文件和新增测试无告警。 |
| OpenSpec | `openspec validate add-detached-companion-bar --strict` 通过。 |

扩展回归超时前出现的三项既有失败分别是属性替身缺少 `copy`、序列化替身缺少 `_metadata_generation` 和 Windows 窗口标题的路径断言。[前序基线报告](../label_manager_responsive_init_20261130/README.md)

标注目录末段补跑在属性上传及 Windows 重新打开临时视频文件的用例中复现了基线失败。控件批次的两项结果也与已有记录相符，分别为亮度对比度定时和透明度提示文案断言。[标注基线记录](../label_manager_responsive_init_20261130/README.md) · [控件基线记录](../maintenance_baseline_20261117/REPORT.md)

## 原生双屏联调

- 使用 Windows 原生 Qt 和两张合成图。主窗口留在主屏，工具栏移动到副屏。验证了文件搜索和列表可见，主窗口侧栏和状态栏隐藏。
- 通过 QtTest 操作横向和纵向分隔条，两列与三列布局的尺寸均随拖动变化。从副屏控件输入默认快捷键 `D` 和 `R`，主窗口切换图片并进入矩形绘制。
- 关闭主窗口并启动新进程后，工具栏自动回到同一副屏。重启前后窗口边界为 `(2660, 80, 1120, 781)`，三列宽度为 `[463, 262, 363]`，各列竖向尺寸一致。
- 离屏用例模拟了启动时保存的屏幕缺失以及运行中的屏幕移除通知。2026-12-01 用户确认真实标题栏拖拽及物理断开副屏人工验收已通过。

## Code Review 修复与复验（2026-12-01）

- 修复 `change_output_dir_dialog()` 在弹出态直接调用 `statusBar().show()` 导致主状态栏重新弹出的问题，改为弹出态下保持隐藏并记录 `_status_bar_was_visible = True`。
- 修复 `CompanionBarWindow.save_layout()` 对 `self.screen()` 未判空的问题。
- 修复 `_send_canvas_key()` 中 `Esc` 未冒泡至 `LabelingWidget.keyPressEvent` 以及 `_trigger_shortcut()` 多 `QAction` 命中时静默吞键的问题。
- 修复 3 列模式下隐藏列首次变为可见时水平分隔条宽度仍为 `0` 的问题。
- 补充 4 项回归用例后，重跑 `tests/test_widgets/test_companion_bar.py`：**13 passed**（48.36s），`black --check`、`flake8` 与 `openspec validate add-detached-companion-bar --strict` 均通过。

CI 排除项 `tests/test_widgets/test_toolbar_layout.py` 和 `tests/test_pointcloud` 未运行。
