# Code Review 遗留低优先级记录（2026-12-02）

- 评审对象：提交 `31a0cd7a`（`feat(canvas): 新增 Alt 自由手绘多选矩形`）
- 所属分支：`codex/4.2.1/alt-freehand-selection`
- 评审结论：通过，无阻塞性问题；定向测试 57 passed，`black --check` / `flake8` 通过，人工实测已通过。以下 2 项为低优先级观察与可选改进备忘，暂不阻塞交付。

---

## 1. [Low / 行为权衡] `set_editing(False)` 中断自由手绘时跳过 `deselect_shape()`

- **代码位置**：`anylabeling/views/labeling/widgets/canvas.py`（`Canvas.set_editing`，约 L2470-L2476）
- **现状说明**：
  ```python
  if not value:  # Create
      self.un_highlight()
      # A mode switch can interrupt a stroke while its press is held.
      if not (self._freehand_cancelled and self._pointer_down):
          self.deselect_shape()
  ```
  当用户在按住 `Alt + 左键` 拖拽中途切换至创建模式（`CREATE`）时，`_cancel_freehand_selection()` 会将 `_freehand_cancelled` 置为 `True`，随后跳过 `self.deselect_shape()`。
- **权衡分析**：
  - 当前做法严格满足 `AFS-02` 的“切换模式时原有 `selected_shapes` 保持不变”，并通过了 `test_cancel_removes_preview_and_owns_the_rest_of_the_gesture[mode]`。
  - 代价是进入 `CREATE` 模式后画布上仍保留编辑态的高亮选中框，而 `Ctrl + 框选` 或正常切换至 `CREATE` 模式时均会清空选区。
- **后续可选动作**：若后续交互上希望进入创建模式始终清空选中态，可移除该特判并同步调整 `AFS-02` 及对应单测断言；否则维持现状即可。

---

## 2. [Low / 极小边界] `_freehand_alt_captured` 在 `keyReleaseEvent` 中提前 `return`

- **代码位置**：`anylabeling/views/labeling/widgets/canvas.py`（`Canvas.keyReleaseEvent`，约 L7043-L7050 与 L7059-L7067）
- **现状说明**：
  ```python
  if key == Qt.Key.Key_Alt and (
      self._freehand_alt_captured or self._freehand_owns_left_press()
  ):
      if not ev.isAutoRepeat():
          self._cancel_freehand_selection()
          self._freehand_alt_captured = False
      ev.accept()
      return
  ```
- **边界场景**：若用户在完成一次 `Alt + 左键` 自由手绘后**持续按住 `Alt` 不松手**，同时通过其他途径选中了可擦除顶点的多边形并触发了顶点橡皮擦（`self._vertex_erasing = True`），随后松开 `Alt` 时，上述分支会先命中并提前 `return`，跳过下方 `self._vertex_erasing = False` 与光标恢复逻辑。
- **后续可选动作**：该组合操作在实际使用中概率极低；若后续修改相关区域，可在启动顶点橡皮擦时顺手重置 `self._freehand_alt_captured = False`，即可彻底消除耦合。
