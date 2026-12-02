## 1. 统计汇总与格式化纯逻辑

- [x] 1.1 实现选中对象按类别统计与格式化辅助函数（固定截断阈值 `N = 6`，按大小写不敏感字母序排列，空标签归入兜底名称，返回摘要文本与完整多行 Tooltip，选区为空时返回空串），覆盖 SCS-01、SCS-02、SCS-03、SCS-04。

## 2. 主窗口状态栏与 Companion Bar 双端挂载

- [x] 2.1 在 `LabelingWidget.__init__` 中新增主窗口底部状态栏永久区只读组件 `self.selection_stats_status`（与 `self.shape_filter_status` 并排，默认隐藏），并实现统一刷新方法 `_update_selection_stats`，覆盖 SCS-01、SCS-05。
- [x] 2.2 在 `CompanionBarWindow` 中新增底部 `status_bar` 永久区只读组件 `self.selection_stats_status` 与 `set_selection_stats(text, tooltip)` 接口，并在 `LabelingWidget.detach_to_companion_bar` 打开 Companion Bar 时立即同步当前选区统计，覆盖 SCS-05。

## 3. 全路径联动刷新

- [x] 3.1 在 `shape_selection_changed` 与 `reset_state` 挂接 `_update_selection_stats`，确保画布点选/框选/自由手绘多选/全选/列表多选与切图清空均即时更新，覆盖 SCS-01、SCS-06。
- [x] 3.2 核查并在 `edit_label`、`_relabel_selection`、`batch_edit_labels`、`undo_shape_edit`、`redo_shape_edit` 等改类与撤销重做入口补齐 `_update_selection_stats` 调用，确保不残留过期计数且不引入脏状态或撤销记录，覆盖 SCS-06。

## 4. 自动化测试与交付收尾

- [x] 4.1 新增单元测试覆盖纯统计与格式化逻辑（空选、单选、多选、大小写混合字母序、空标签兜底、恰好 6 类不截断、超过 6 类截断及完整 Tooltip），覆盖 SCS-01 至 SCS-04。
- [x] 4.2 新增离屏 Qt 集成测试覆盖主窗口状态栏与 Companion Bar 双端显示同步、打开 Companion Bar 瞬时同步、批量改类/撤销重做/切图重置后的实时刷新，覆盖 SCS-05、SCS-06。
- [x] 4.3 运行受影响测试目录、`black --check`、`flake8`，登记 `docs/custom_changes/`（新 CUSTOM 编号）与 `docs/version-management/操作记录.md`，并同步更新 `openspec/PENDING_TASKS.md`。
