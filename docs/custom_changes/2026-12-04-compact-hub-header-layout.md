# CUSTOM-146：信息与筛选中心顶部紧凑两行布局调整

- 状态：已验证（离屏专项 41/41 通过，`black`/`flake8` 与 OpenSpec strict 通过，待用户真实窗口视觉确认）
- 功能分类：原功能修改（对 `CUSTOM-143` `Info & Filter Hub` 顶部控制区布局优化）
- 创建日期、最后更新日期：2026-12-04（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1；在分支 `codex/4.2.1/add-overview-jump-and-selection` 上自 `191b804d` 实施，计划集成目标为 `codex/4.2.1-baseline-organization`。
- 实现提交 / PR：本地实现，待远端推送与合入授权。
- 工作区已有修改、前置依赖：依赖 `CUSTOM-143`（`Info & Filter Hub`）；工作区原有无关未提交文件保持原样未纳入暂存区。

## 问题与目标

- **原行为**：`Info & Filter Hub` 顶部区域由 3 行 `QGridLayout` 筛选栏 + 1 行无底色摘要标签组成，共占 4 行高度，且类别/组号控件被横向过度拉伸、「数据集总览」按钮缺少图标。
- **目标行为**：按目标效果图收紧为**紧凑两行布局**——第 1 行单行水平排布（左：`标签 · 组号 · 显示 · 反选 · 清除`；右：`列数 · 带图标数据集总览`），第 2 行为带柔和底色边框的独立摘要条带（左：`对象/类别/组/选区` 摘要；右：按需显示的 `filter_status`），并保持窄窗下可正常缩至 `<= 980 px` 触发双页签模式。

## 修改位置与方法

| 文件 / 函数 | 原行为 | 改后行为 | 迁移注意事项 |
| --- | --- | --- | --- |
| `anylabeling/views/labeling/widgets/companion_bar.py`（`FilterBar`、`CompanionBarWindow`） | 3 行 `QGridLayout` + 独立前缀 `QLabel` + 独立第 4 行 `summary` | 改为单行 `QHBoxLayout`（内联短文案 + `AdjustToMinimumContentsLengthWithIcon` + `minimumSizeHint` 宽度解绑 + `overview` 复用 `chart-column` 图标）与第 2 行带柔和底色 `summary_bar`（左 `summary`、右 `filter_status`） | 保持全部 `FilterBar` 属性名与 `itemData` 契约不变 |
| `anylabeling/resources/translations/zh_CN.ts` 及编译产物 | 仅含长文案词条 | 新增 `Label (%n)`、`Display: Dim`、`Display: Hide`、`Invert`、`Clear` 等短文案词条并通过 `scripts/compile_languages.py` 重编 `resources.py` 与 `zh_CN.qm` | 禁止手改 `resources.py` |
| `tests/test_widgets/test_companion_bar.py` | 无顶部两行几何对齐断言 | 新增 `test_hub_header_uses_compact_two_row_layout_and_icon` 验证第 1 行 7 控件同行左到右顺序、`overview` 图标非空及第 2 行摘要与筛选状态同行 | 同步保留全部 7 项窄窗/几何夹逼回归用例 |

详细规格见 OpenSpec 变更：[proposal.md](../../openspec/changes/compact-hub-header-layout/proposal.md) · [design.md](../../openspec/changes/compact-hub-header-layout/design.md) · [spec.md](../../openspec/changes/compact-hub-header-layout/specs/hub-header-layout/spec.md) · [tasks.md](../../openspec/changes/compact-hub-header-layout/tasks.md)。

## 兼容与数据影响

- 无标注数据格式或 `info_filter_hub/*` 配置键变化；所有 `FilterBar` 属性与信号保持兼容。

## 验证

- 在 Windows Conda `x-anylabeling-cu12`（离屏 PyQt6 + `.tmp/` 隔离 `--basetemp`）运行：
  - `tests/test_widgets/test_companion_bar.py`、`tests/test_widgets/test_custom_feature_icons_and_toolbar.py`、`tests/test_labeling/test_selection_category_stats_integration.py` 共 **41/41 passed**（修正 `FilterBar.minimumSizeHint` 后全部 7 项窄窗/几何夹逼用例及新增两行布局用例 9/9 复测通过）。
  - `black --check anylabeling/views/labeling/widgets/companion_bar.py` 通过，`flake8` 零告警，`openspec validate --all --strict` 44/44 通过。
- 未覆盖项：全量测试、CI 排除项（`test_toolbar_layout.py` 与 `test_pointcloud/`）及真实屏幕视觉验收。

## 迁移与回退

- 单次本地提交，可直接 `git revert` 回退至原 4 行布局。

## 后续修订

| 日期 | 原因 | 实际改动 / 提交 | 验证结果 |
| --- | --- | --- | --- |
| 2026-12-04 | 按目标效果图将 Hub 顶部 4 行布局收紧为紧凑两行布局 | 新增 OpenSpec `compact-hub-header-layout`、重构 `FilterBar` 与 `summary_bar`、重编翻译资源并补齐布局测试 | 41/41 专项通过，`black`/`flake8`/OpenSpec strict 通过 |
