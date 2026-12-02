# CUSTOM-137：矩形框中心点类别图标显示

- 状态：已验证
- 功能分类：新增本地能力
- 创建日期、最后更新日期：2026-12-02（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1 / `03401c50`（分支 `codex/4.2.1/stabilize-rectangle-hover-selection`）
- 实现提交 / PR：中心图标 `65270b09`；管理器与图例从方案提交 `bc48726b` 实施，与本记录同批保存于 `codex/4.2.1/rectangle-center-display`
- 工作区已有修改、前置依赖：保留工作区既有 `.gitignore`、`AGENTS.md` 及 `docs/development/` 等无关修改，不混入本次提交

## 问题与目标

- **目标**：借鉴「关键点显示预设」功能，为普通矩形框（`rectangle`）提供轻量级中心点类别图标显示模式，适合密集目标去遮挡。
- **行为**：
  1. 开启后，对每个普通矩形框计算中心点坐标（`bounding_rect().center()`），不修改原始标注数据。
  2. 隐藏未选中/未悬停矩形的原始边框与遮罩，在中心点按类别绘制高对比度几何图标（支持类别预设符号与可选颜色；未配置预设的类别按类别名稳定映射到内置符号并默认跟随类别颜色）。
  3. 选中或悬停矩形时恢复显示原始矩形轮廓，点击中心图标可命中对应矩形框。
  4. 在 `View` 菜单提供 `Rectangle Center Icon Display` 开关并持久化到用户配置。
  5. 在「矩形中心显示管理器」调整图标尺寸、悬停或选中时的轮廓，以及每个类别的符号和颜色。保存成功后画布和图例立即更新。
  6. 「矩形中心图例」可独立开启。画布下方单行展示当前可见矩形的类别和图标，随切图、筛选及标注编辑更新。类别较多时可横向滚动。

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
| `anylabeling/views/labeling/widgets/rectangle_center_display_dialog.py` | 需手写预设配置，没有矩形图例 | 弹窗直接编辑并预览符号，图例复用画布的符号和配色 | 颜色留空时跟随类别 |
| `LabelingWidget` 的 View 菜单与标注列表刷新 | 只维护中心图标开关 | 增加管理器和图例入口，复用用户配置事务，并随图像、可见性和标注更新图例 | 校验或写入失败时保留草稿和已保存状态 |
| 简体中文 Qt 翻译 | 没有矩形中心文案 | 补充 View 菜单、弹窗和图例文案 | 用 `scripts/compile_languages.py` 生成 `.qm` 与 `resources.py` |

## 兼容与数据影响

- 默认关闭（`enabled: false`），不影响现有标注文件格式与默认渲染行为。
- 中心点坐标为显示层实时计算，不写入 JSON/YAML 标注文件。
- 旧配置没有 `legend` 字段时默认关闭图例。读取该格式时将旧 Qt 八位颜色 `#AARRGGBB` 转为界面用的 `#RRGGBBAA`，因此旧预设的实际颜色和透明度可以延续。下一次成功保存时会写入新格式。

## 验证

- 环境：`C:\Users\20441\.conda\envs\x-anylabeling-cu12\python.exe`（Windows offscreen）。
- 单元测试：`pytest tests/test_canvas/test_rectangle_center_display.py tests/test_canvas/test_keypoint_display_presets.py --basetemp=.tmp/pytest-rc -vv -o faulthandler_timeout=30` -> **22 passed**（5 项新增 + 17 项关键点预设回归）。
- 格式与静态检查：`black --check` 5 个源码文件全部通过；`flake8` 检查新增与修改模块 0 警告。
- 未覆盖：未在真实有头界面手工试画，未运行全量测试及 CI 排除的 `test_toolbar_layout.py`、`test_pointcloud`。

### 管理器与图例

- Windows 下在 `x-anylabeling-cu12` 环境使用 Qt offscreen。矩形中心显示与关键点显示预设定向回归通过 30 项，其中矩形中心显示 13 项。覆盖旧配置与八位颜色迁移、图例滚动、类别增删改和切图、配置落盘、校验与保存失败回滚。
- `tests/test_canvas` 与 `tests/test_widgets` 合计通过 889 项及 85 个子用例。亮度／对比度更新节流、画布调整提示文案这两项失败在起点提交 `bc48726b` 上复现。
- `tests/test_labeling` 通过 337 项及 49 个子用例。11 项失败（含 2 个子用例）均在起点提交复现，涉及数字键绘制测试替身、属性编辑及导入、窗口标题的路径断言和 Windows 下重开临时视频文件。
- `tests/test_settings` 通过 90 项及 9 个子用例，跳过 1 项。
- `black --check` 通过。新增及更改的独立模块和本次测试文件通过 `flake8`；`label_widget.py` 的 3 条未使用变量和 3 条复杂度提示与起点一致。
- 使用编译后的中文资源离屏核对了 40 像素图标的弹窗与图例。未运行全量测试、桌面人工试画、CI 排除的工具栏布局和点云测试。

## 迁移与回退

- 中心图标和图例可在 View 菜单独立关闭。
- 仅撤销管理器与图例时，回退本记录同批的实现提交。需要把随后保存的八位颜色带回旧版本时，将 `#RRGGBBAA` 转回 `#AARRGGBB`。
