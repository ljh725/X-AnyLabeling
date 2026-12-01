# CUSTOM-136 批次 1 验证

在 Windows 的 `x-anylabeling-cu12` 环境使用 Python 3.12.12 和 PyQt6 offscreen 运行。每次测试使用仓库 `.tmp` 下的独立配置和临时目录。

| 检查 | 结果 |
| --- | --- |
| `pytest tests/test_canvas -vv -o faulthandler_timeout=30` | 785 个用例、83 个子用例通过，耗时 20.62 秒，外层硬超时 480 秒 |
| 两个改动源码文件的 `black --check` | 通过 |
| 两个改动源码文件的 `flake8` | `Canvas.mouseReleaseEvent` 有一条 C901 告警，复杂度 22，在起点 `083894d0` 同样为 22 |

新增测试覆盖外框边优先、小框中心保留、边距离及面积和绘制顺序、水平与垂直光标及边高亮像素、轻点历史、四档缩放下的 3.5 像素拖边门槛、单次撤销、切图取消及修饰键和锁定保护。原有 `CUSTOM-130` 拖边优先、中点把手与边界容差用例随画布回归通过。

本次回归范围为 `tests/test_canvas/`。工具栏布局、点云及两份真实图片的人工验收未运行。
