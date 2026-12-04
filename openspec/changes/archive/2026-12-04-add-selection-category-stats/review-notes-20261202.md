# Code Review 遗留低优先级记录（2026-12-02）

- 评审对象：提交 `7a81eba3`（`feat(labeling): 新增选中对象类别统计`）
- 所属分支：`codex/4.2.1/selection-category-stats`
- 评审结论：通过，无阻塞性问题；定向测试 13 passed，`black --check` / `flake8` 通过，人工核实已通过。以下 1 项为低优先级观察与可选改进备忘，暂不阻塞交付。

---

## 1. [Low / 极小边界] 类别名含尖括号片段时 Qt Tooltip 可能触发富文本嗅探

- **代码位置**：
  - `anylabeling/views/labeling/label_widget.py`（`LabelingWidget._update_selection_stats`，约 L6816-L6832）
  - `anylabeling/views/labeling/widgets/companion_bar.py`（`CompanionBarWindow.set_selection_stats`，约 L293-L297）
- **现状说明**：
  主窗口与 Companion Bar 的统计 `QLabel` 均已显式设置 `setTextFormat(Qt.TextFormat.PlainText)`，正文不会将 `<...>` 误判为 HTML；但 `QWidget.setToolTip(tooltip)` 在 Qt 中默认按 `Qt.mightBeRichText()` 自动检测富文本。
- **边界场景**：
  若项目中存在包含类似 `<b>`、`<tag>` 的尖括号类别名，`setToolTip()` 可能被按 HTML 渲染，导致尖括号片段被吞且多行 `\n` 被折叠成单行。
- **后续可选动作**：
  若实际业务类别可能包含尖括号，可在展示层仅当 `Qt.mightBeRichText(tooltip)` 为真时使用 `Qt.convertFromPlainText(tooltip)`（或 HTML 转义包裹）处理，并同步补充含尖括号类别名的回归测试；常规类别名维持现状即可。
