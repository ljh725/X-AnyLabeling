# CUSTOM-137：矩形框中心点类别图标显示

- 状态：已验证
- 功能分类：新增本地能力
- 创建日期、最后更新日期：2026-12-02（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1 / `03401c50`（分支 `codex/4.2.1/stabilize-rectangle-hover-selection`）
- 实现提交 / PR：本地分支 `codex/4.2.1/rectangle-center-display`（待提交后补充 commit）
- 工作区已有修改、前置依赖：保留工作区既有 `.gitignore`、`AGENTS.md` 及 `docs/development/` 等无关修改，不混入本次提交

## 问题与目标

- **目标**：借鉴「关键点显示预设」功能，为普通矩形框（`rectangle`）提供轻量级中心点类别图标显示模式，适合密集目标去遮挡。
- **行为**：
  1. 开启后，对每个普通矩形框计算中心点坐标（`bounding_rect().center()`），不修改原始标注数据。
  2. 隐藏未选中/未悬停矩形的原始边框与遮罩，在中心点按类别绘制高对比度几何图标（支持类别预设符号与可选颜色；未配置预设的类别按类别名稳定映射到内置符号并默认跟随类别颜色）。
  3. 选中或悬停矩形时恢复显示原始矩形轮廓，点击中心图标可命中对应矩形框。
  4. 在 `View` 菜单提供 `Rectangle Center Icon Display` 开关并持久化到用户配置。

## 修改位置与方法

| 文件 / 函数 | 原行为 | 改后行为 | 迁移注意事项 |
| --- | --- | --- | --- |
| `anylabeling/views/labeling/rectangle_center_display.py` | 无 | 定义配置模型 `RectangleCenterPreferences`、`RectangleCenterDefinition` 及配置解析校验 `read_rectangle_center_preferences` | 复用 `keypoint_display.py` 的 `SYMBOLS`、`MIN_SIZE`、`MAX_SIZE` |
| `anylabeling/views/labeling/widgets/keypoint_markers.py` | `KeypointMarkers` 内部实现背景采样 | 抽离公共 `BackdropSampler` 供关键点与矩形中心图标共享 | 保持关键点显示行为不变 |
| `anylabeling/views/labeling/widgets/rectangle_center_markers.py` | 无 | 实现 `RectangleCenterMarkers`（中心点计算、类别样式映射、命中距离与绘制） | 仅针对 `shape_type == "rectangle"` |
| `anylabeling/views/labeling/widgets/canvas.py` | 始终绘制矩形框与遮罩 | 在 `paintEvent`（含 `show_masks`）与 `_shape_hit_candidates` 中接入 `rectangle_center_markers` | 选中/悬停时恢复显示矩形轮廓 |
| `anylabeling/views/labeling/label_widget.py` | 无对应开关 | 在 `View` 菜单添加 `Rectangle Center Icon Display` 开关与配置持久化 | 复用 `persist_user_preferences` |
| `anylabeling/configs/xanylabeling_config.yaml` | 无对应配置项 | 新增默认配置 `rectangle_center_display: null` | 默认关闭 |
| `tests/test_canvas/test_rectangle_center_display.py` | 无 | 新增 5 项单元测试覆盖配置、样式、隐藏/显露、命中与菜单持久化 | 运行需传 `--basetemp=.tmp/pytest-rc` |

## 兼容与数据影响

- 默认关闭（`enabled: false`），不影响现有标注文件格式与默认渲染行为。
- 中心点坐标为显示层实时计算，不写入 JSON/YAML 标注文件。

## 验证

- 环境：`C:\Users\20441\.conda\envs\x-anylabeling-cu12\python.exe`（Windows offscreen）。
- 单元测试：`pytest tests/test_canvas/test_rectangle_center_display.py tests/test_canvas/test_keypoint_display_presets.py --basetemp=.tmp/pytest-rc -vv -o faulthandler_timeout=30` -> **22 passed**（5 项新增 + 17 项关键点预设回归）。
- 格式与静态检查：`black --check` 5 个源码文件全部通过；`flake8` 检查新增与修改模块 0 警告。
- 未覆盖：未在真实有头界面手工试画，未运行全量测试及 CI 排除的 `test_toolbar_layout.py`、`test_pointcloud`。

## 迁移与回退

- 仅撤销本功能可直接回退本功能对应提交，或将 `rectangle_center_display.enabled` 设为 `false`。
