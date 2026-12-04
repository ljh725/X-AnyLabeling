## 1. 架构决策（单线程 + `QProgressDialog`）

- 复用项目内 `OverviewDialog.get_label_infos()`（`overview_dialog.py:212-286`）已验证的模式：在扫描循环中通过 `QProgressDialog.setValue()` 触发 Qt 事件处理，使进度框可重绘且能响应 `Cancel` 按钮，消除主界面“假死”。
- 不引入后台线程，避免 `self.parent.unique_label_list`、`self.parent._get_rgb_by_label()` 与 `self.parent.label_info` 的跨线程访问及窗口销毁竞态。

## 2. 关键实现细节

1. **进度框归属与显示阈值**
   - 此时 `LabelModifyDialog` 尚未完成 `init_ui()` 和显示，因此 `QProgressDialog` 的父对象设为 `self.parent`，`WindowModality` 设为 `Qt.WindowModality.WindowModal`。
   - 样式复用 `anylabeling/views/labeling/utils/style.py` 的 `get_progress_dialog_style(color="#1d1d1f", height=20)`。
   - 保留合理的 `minimumDuration`（如 `500` ms 或 Qt 默认 `4000` ms）：小数据集和单元测试会在阈值内完成，不闪现弹窗、不阻塞 offscreen 测试；大数据集超过阈值后自动展示进度条。
   - 当 `len(self.image_file_list) == 0` 时直接跳过扫描，避免 `0/0` 进度框边界问题。

2. **取消状态与无副作用保证**
   - 在 `LabelModifyDialog.__init__()` 中初始化 `self._scan_canceled = False`。
   - `init_label_info()` 保持“阶段 A（纯读取 JSON 收集 `classes`）”与“阶段 B（写入 `unique_label_list` 与 `label_info`）”的严格分离：
     - 阶段 A 循环内更新 `progress_dialog.setValue(i + 1)` 并检查 `if progress_dialog.wasCanceled():`。
     - 一旦检测到取消，置 `self._scan_canceled = True` 并直接 `return`，**不执行**阶段 B，保证取消操作对主窗口标签状态零污染。
     - 通过 `try ... finally: progress_dialog.close()` 保证任何路径退出都关闭进度框。

3. **初始化与入口联动**
   - `LabelModifyDialog.__init__()` 在 `self.init_label_info()` 之后判断：仅当 `not self._scan_canceled` 时才调用 `self.init_ui()`。
   - `label_widget.py:4466` 的 `label_manager()` 在实例化 `LabelModifyDialog` 后检查 `if getattr(modify_label_dialog, "_scan_canceled", False): return`，不再调用 `modify_label_dialog.exec()`。

## 3. 已知权衡

- 按单线程约束，若单次 `open()` / `json.load()` 底层 I/O 本身卡住（如网络盘超时），界面仍需等待该次读取返回后才能刷新；后续如有需要，可在不改外部接口的前提下将阶段 A 替换为 `QThread` worker。
