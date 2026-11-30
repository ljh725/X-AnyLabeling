## 1. 标签管理器初始化与取消机制改造

- [x] 1.1 在 `anylabeling/views/labeling/widgets/label_dialog.py` 的 `LabelModifyDialog.__init__()` 中增加 `_scan_canceled = False` 状态，并在取消时跳过 `init_ui()`。
- [x] 1.2 在 `LabelModifyDialog.init_label_info()` 的 JSON 扫描循环中接入 `QProgressDialog`（使用 `get_progress_dialog_style`、`WindowModal`、`try ... finally` 关闭），支持 `wasCanceled()` 提前退出且不执行后续 `unique_label_list` / `label_info` 写入。
- [x] 1.3 在 `anylabeling/views/labeling/label_widget.py` 的 `label_manager()` 中检查 `_scan_canceled`，若已取消则直接返回，不执行 `exec()`。

## 2. 测试与验证

- [x] 2.1 在 `tests/test_labeling/` 补充单测：覆盖“正常扫描完成初始化”、“扫描中途取消后不修改 `unique_label_list` / `label_info` 且跳过 `init_ui`”以及“空文件列表”场景。
- [x] 2.2 运行 `tests/test_labeling/test_label_manager_locks.py`、`tests/test_correction_metrics/test_taxonomy_wiring.py` 及 `tests/test_labeling` 目录确认无回归。
- [x] 2.3 运行 `black --check` 与 `flake8` 检查改动文件风格合规（行宽 79）。

## 3. 仓库记录

- [x] 3.1 按 `AGENTS.md` 约定在 `docs/custom_changes/` 新增记录并在 `docs/custom_changes/README.md` 登记。
