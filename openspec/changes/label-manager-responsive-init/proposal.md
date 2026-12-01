## Why

`LabelModifyDialog.__init__()`（`anylabeling/views/labeling/widgets/label_dialog.py:829`）在构建对话框界面前同步调用 `init_label_info()`，在主线程中逐个读取全部图片对应的 JSON 标注文件。扫描期间既无进度提示，也未处理 Qt 事件循环，导致数据集较大时窗口迟迟不出现、主界面表现为卡死且无法取消。

遵循奥卡姆剃刀原理，暂不引入多线程与复杂的异步生命周期管理，先以最小改动解决事件阻塞与可取消反馈问题。

## What Changes

- 为 `LabelModifyDialog.init_label_info()` 增加基于 `QProgressDialog` 的单线程扫描进度反馈与事件响应（对齐 `OverviewDialog.get_label_infos()` 现有模式）。
- 支持扫描期间点击取消：取消后立即中止扫描，不修改主窗口 `unique_label_list` 与 `label_info`，并跳过打开标签管理器弹窗。
- 使用 `try ... finally` 确保进度框在正常完成、用户取消或异常时都能正确关闭。

## Capabilities

### New Capabilities

- `label-manager-responsive-init`：描述标签管理器启动扫描时的进度反馈、事件响应、取消安全回退及向后兼容行为。

### Modified Capabilities

无。

## Non-Goals

- 暂不引入 `QThread` / `ThreadPoolExecutor` 多线程扫盘。
- 暂不改动 `OverviewDialog` 现有实现。
- 暂不引入基于 `mtime` 的跨次缓存或增量索引。

## Impact

- 仅涉及 `anylabeling/views/labeling/widgets/label_dialog.py`（`LabelModifyDialog.__init__`、`init_label_info`）与 `anylabeling/views/labeling/label_widget.py`（`label_manager()`）。
- 需保持对现有单测 `tests/test_labeling/test_label_manager_locks.py`（直接实例化 `LabelModifyDialog(parent)` 后立即访问表格）的完全兼容。
