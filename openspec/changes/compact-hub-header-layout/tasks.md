## 1. 顶部紧凑两行布局改造

- [x] 1.1 重构 `anylabeling/views/labeling/widgets/companion_bar.py` 中的 `FilterBar`：将原 3 行 `QGridLayout` 改为单行 `QHBoxLayout`，左侧依次紧凑放置 `label`、`group_id`、`mode`、`invert`、`clear`，中间 `addStretch(1)`，右侧放置 `columns` 与带 `view.actions.overview.icon()` 图标的 `overview` 按钮；移除独立前缀 `QLabel` 改为控件内联前缀文案并设置合理紧凑 `SizePolicy` 与完整 `ToolTip`。
- [x] 1.2 在 `CompanionBarWindow` 中将 `self.summary` 与 `self.filter_bar.filter_status` 装入带柔和浅底色与圆角边框的独立第 2 行 `QFrame` 摘要条带（左 `summary`、右 `filter_status`），保持 `filter_bar.filter_status` 属性引用与既有同步逻辑不变。
- [x] 1.3 在 `anylabeling/resources/translations/zh_CN.ts` 补齐紧凑短文案词条（如 `Label`、`Label (%n)`、`Group ID`、`Display: Dim`、`Display: Hide`、`Invert`、`Clear` 等）并在 `x-anylabeling-cu12` 环境运行 `scripts/compile_languages.py` 重编资源产物。

## 2. 验证与台账收尾

- [x] 2.1 在 `tests/test_widgets/test_companion_bar.py` 补充紧凑两行布局回归测试，验证：1）第 1 行 7 个控件同水平行且从左到右顺序正确（`label < group_id < mode < invert < clear < columns < overview`）；2）`overview` 按钮图标非空；3）第 2 行 `summary` 与 `filter_status` 位于同一摘要条带且在筛选栏下方；4）中文翻译加载正常。
- [x] 2.2 在 `x-anylabeling-cu12` 环境运行 `tests/test_widgets/test_companion_bar.py`、`tests/test_widgets/test_custom_feature_icons_and_toolbar.py`、`tests/test_labeling/test_selection_category_stats_integration.py`、`black --check`、`flake8` 与 `openspec validate --all --strict`。
- [x] 2.3 登记 `CUSTOM-146`、`docs/custom_changes/README.md`、`openspec/PENDING_TASKS.md` 与 `docs/version-management/操作记录.md`，勾选全部任务并完成本地提交。
