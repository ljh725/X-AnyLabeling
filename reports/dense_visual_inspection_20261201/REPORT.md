# CUSTOM-136 验证

## 批次 1

在 Windows 的 `x-anylabeling-cu12` 环境使用 Python 3.12.12 和 PyQt6 offscreen 运行。每次测试使用仓库 `.tmp` 下的独立配置和临时目录。

| 检查 | 结果 |
| --- | --- |
| `pytest tests/test_canvas -vv -o faulthandler_timeout=30` | 785 个用例、83 个子用例通过，耗时 20.62 秒，外层硬超时 480 秒 |
| 两个改动源码文件的 `black --check` | 通过 |
| 两个改动源码文件的 `flake8` | `Canvas.mouseReleaseEvent` 有一条 C901 告警，复杂度 22，在起点 `083894d0` 同样为 22 |

新增测试覆盖外框边优先、小框中心保留、边距离及面积和绘制顺序、水平与垂直光标及边高亮像素、轻点历史、四档缩放下的 3.5 像素拖边门槛、单次撤销、切图取消及修饰键和锁定保护。原有 `CUSTOM-130` 拖边优先、中点把手与边界容差用例随画布回归通过。

本次回归范围为 `tests/test_canvas/`。工具栏布局、点云及两份真实图片的人工验收未运行。

## 批次 2

对照起点为 `ae9c6071`。测试环境继续使用 Windows、Python 3.12.12 和 PyQt6 offscreen。各组启用配置隔离、`faulthandler_timeout=30` 和外层硬超时。

| 检查 | 结果 |
| --- | --- |
| 定向筛选、标签锁定、切图、工具栏及画布退隐 | 51 个用例、4 个子用例通过 |
| `tests/test_canvas/` | 788 个用例、83 个子用例通过 |
| `tests/test_labeling/` | 两批运行并补测后，346 个收集用例中 340 个通过、6 个既有用例失败。另有 49 个子用例通过及 2 个既有子用例失败。 |
| `tests/test_widgets/`，排除工具栏布局 | 目录运行中 67 个用例和 2 个子用例通过。另有 2 个已记录的失败，分别涉及亮度对比度节流及透明度提示文案。之后补充的右键隐藏优先级用例在定向复测通过。 |
| Qt 简体中文资源 | 用应用的内嵌资源路径加载并核对模式和计数文本 |
| Black、flake8 | 五个改动源码文件通过 Black。flake8 保留八条已有告警，其中 `Shape.paint` 复杂度从 53 增至 54。原有两条告警随改动移除。 |
| OpenSpec | `openspec validate add-dense-visual-inspection --strict` 通过，任务进度为 9/13 |

定向测试覆盖菜单鼠标勾选、主窗口和独立工具栏双向同步、重启恢复、打开无标注图片时保留勾选、绘制豁免、手动和按类隐藏优先级，以及退隐轮廓像素、点选、预选边、框选和组选择。

标注目录中有三个数字键用例的测试替身缺少新绘入口，接入实际入口后定向复测全部通过。目录剩余失败与前序基线一致，涉及属性测试替身、Windows 路径断言、属性面板上传和 Windows 重开临时视频文件。[前序标注基线](../label_manager_responsive_init_20261130/README.md)

工具栏布局、点云和两份真实图片的人工验收未运行。[前序控件基线](../detached_companion_bar_20261201/REPORT.md)

## 批次 3

对照起点为 `84c4b50c`。自动化使用 Windows、Python 3.12.12 和 PyQt6 offscreen，配置与 QSettings 按用例隔离。各测试批次有外层硬超时与 `faulthandler_timeout=30`。

| 检查 | 结果 |
| --- | --- |
| 定向复测 | 四角长度、几何命中、背景隐藏、悬停重绘、轮切、锁定、直接删除及主窗口撤销共 13 项通过。数字提示菜单位置与双入口 QSettings 恢复另有 2 项通过。 |
| `tests/test_canvas/` | 797 个用例与 83 个子用例通过。 |
| `tests/test_labeling/` | 分批并补测后 340 个用例、49 个子用例通过。6 个用例和 2 个子用例的失败与批次 2 相同。新增菜单位置一度打断原有入口相邻顺序，调整后定向复测通过。 |
| `tests/test_widgets/`，排除工具栏布局 | 70 个用例、2 个子用例通过，另有批次 2 已记录的两项失败。 |
| Black 与 flake8 | 五个改动的 Python 源码文件通过 Black。仓库级 Black 检查报告 69 个其他文件的既有格式差异及 3 个历史报告快照语法错误。仓库级 flake8 报告既有问题。改动源码仍有开工时的 8 条告警，`Shape.paint` 复杂度从 54 增为 55。 |
| Qt 简体中文资源 | 通过应用的内嵌路径加载，核对两个开关及轮切状态文案。 |
| OpenSpec | 严格校验通过，进度 12/13。 |

只读加载一份已有记录的课堂重叠样本，包含 19 框、5 类，指针处命中 4 个候选。分别渲染并检查完整框、四角括号、聚光灯和 Tab 轮切。四角模式释放边中段的画面空间，聚光灯仅显示焦点标签，轮切后焦点和类别随即切换。本地对照图保存在忽略目录 `.tmp/`。

### 批次 3 Code Review 修复复验

- 修复 2 项 P1 问题：
  1. 同时开启「四角括号框 + 悬停聚光灯」（或筛选退隐态）时，`_paint_dimmed` 同步尊重 `corner_brackets` 标志，退隐矩形保持淡色四角括号，消除悬停进出时周围框跳变为完整闭合矩形的闪烁。
  2. `_exempt_new_shape_from_filter` 移除多余的前置标签短路，统一交由 `resolve_shape_display` 判定，修复反选筛选（`invert=True`）及仅 Group ID 筛选下新绘制对象未能临时豁免可见的缺陷。
- 同步对齐 `proposal.md` 中 `locked` 框表述，并补充 2 项回归用例：
  - `tests/test_canvas/test_dimmed_shapes.py::test_corner_brackets_stay_bracketed_when_dimmed_by_filter_or_spotlight`
  - `tests/test_widgets/test_companion_bar.py::test_new_drawing_is_exempt_under_inverted_label_and_group_filters`
- 复测结果：`pytest tests/test_canvas/test_dimmed_shapes.py tests/test_widgets/test_companion_bar.py tests/test_labeling/test_shape_filter.py -vv -o faulthandler_timeout=30` 共 **48 passed, 4 subtests passed**；5 个改动源码文件 `black --check` 通过，`flake8` 零新增告警，`openspec validate add-dense-visual-inspection --strict` 通过。

指定的 91 框围坐图与 28 框、5 类课桌图（`c:\Users\20441\Desktop\多目标遮挡案例\`）仍待真实窗口人工视觉验收后勾选任务 `3.4`。工具栏布局和点云用例未运行。

## 重叠矩形悬停稳定化修订

对照起点为 `a04aea95`。使用 Windows、Python 3.12.12、PyQt6，自动化回归使用 offscreen、隔离配置及外层进程硬超时。OpenSpec `stabilize-rectangle-hover-selection` 严格校验通过，任务 5/5。

| 检查 | 结果 |
| --- | --- |
| 定向画布回归 | 139 项通过，覆盖交错矩形单向滑动、嵌套小框、框外经过、预选边轻点及直拖撤销、四角括号展开和轮切复位。 |
| `tests/test_canvas/` | 805 项与 83 个子用例通过。 |
| `tests/test_widgets/`，排除工具栏布局 | 71 项与 2 个子用例通过。两个失败分别为亮度节流信号未在固定时间内到达、透明度提示文案断言。前一批已记录两项。两个相关测试文件复跑为 23 项与 2 个子用例通过、2 项失败。起点副本以相同范围复跑时仅复现文案失败，节流用例通过。 |
| Black 与 flake8 | 本次修改的产品源文件通过 Black。按仓库规则检查 587 个受版本控制的 Python 文件，有 60 个既有格式差异及 3 个历史报告快照解析错误。flake8 仓库级检查有既有告警，4 个改动文件逐一与起点对照无新增告警。 |

在可见 Qt 画布开启四角括号、悬停聚光灯和矩形边编辑。两份真实样本只读加载。桌面操作接口不可用，改用 Qt 逐屏幕像素发送鼠标移动事件，记录全部焦点变化并检查四个位置的实际渲染帧。

- 91 框围坐样本在图像坐标 `y=502.9` 沿 `x=486.7 → 566.0` 回放。起点焦点顺序为 `81 → 51 → 81 → 51`，修订后为 `81 → 51`。矩形 81 在交错区保持焦点，接近其右边时展开完整框并高亮右边，跨出后切换到矩形 51。
- 本机课桌样本现有 25 个矩形、5 类，在图像坐标 `y=1108.6` 沿 `x=1507.5 → 1679.2` 回放，焦点顺序为 `1 → 3`。

本次验证覆盖悬停稳定化轨迹。原变更任务 3.4 的整体验收仍待完成。工具栏布局和点云用例未运行。
