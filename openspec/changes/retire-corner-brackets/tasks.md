## 1. 核对起点与影响面

- [ ] 1.1 实施开工前复核工作分支 `codex/4.2.1/retire-corner-brackets`、起点提交 `23515fc8`（基于 `codex/4.2.1/selection-category-stats`，含 CUSTOM-136 批次 3 与 `6dda128b` 自定义图标；集成目标 `codex/4.2.1-baseline-organization` 建分支时位于 `1cb02b4a`）及工作区无关未提交文件归属，确保仅提交本任务改动。
- [ ] 1.2 使用 Serena `s.lsp` 与全仓 `rg` 复核 `corner_brackets`、`_rectangle_brackets`、`_uses_corner_brackets`、`Corner Brackets` 及 `scan.svg` 的全部引用，确认无新增或遗漏消费者。

## 2. 移除画布与形状的四角括号渲染逻辑

- [ ] 2.1 在 `anylabeling/views/labeling/shape.py` 移除 `Shape._rectangle_brackets` 方法，移除 `Shape._paint_dimmed` 与 `Shape.paint` 的 `corner_brackets` 参数、docstring 说明及四角括号渲染分支。
- [ ] 2.2 在 `anylabeling/views/labeling/widgets/canvas.py` 移除 `corner_brackets_enabled`、`set_corner_brackets_enabled`、`_uses_corner_brackets`，以及 `_paint_dimmed_shapes`、`paintEvent`（含 `show_masks` 跳过逻辑与 `shape.paint` 调用）中的所有四角括号接线。

## 3. 移除菜单、独立工具栏入口与专属资源

- [ ] 3.1 在 `anylabeling/views/labeling/label_widget.py` 移除 `self.corner_brackets_action` 注册，保留 `_add_inspection_view_action` 与 `self.hover_spotlight_action`。
- [ ] 3.2 在 `anylabeling/views/labeling/widgets/companion_bar.py` 从 `FilterBar` 的 `inspection_controls` 中移除 `view.corner_brackets_action`，保留 `view.hover_spotlight_action` 及其布局。
- [ ] 3.3 确认无其他代码引用 `scan.svg` 后，删除 `anylabeling/resources/images/toolbar/scan.svg` 与 `anylabeling/resources/resources.qrc` 中的对应条目，移除 `anylabeling/resources/translations/zh_CN.ts` 中的 `Corner Brackets` 词条，并运行 `scripts/compile_languages.py` 重编资源与翻译产物。

## 4. 清理测试与补充兼容回归

- [ ] 4.1 在 `tests/test_canvas/test_dimmed_shapes.py` 移除 3 个纯四角括号专属用例（`test_corner_brackets_leave_middle_blank_and_keep_full_edge_hit`、`test_rectangle_corner_arms_are_clamped`、`test_corner_brackets_stay_bracketed_when_dimmed_by_filter_or_spotlight`），确认视觉退隐与悬停聚光灯用例保持完整。
- [ ] 4.2 更新共用测试：`tests/test_canvas/test_rectangle_edge_migration.py` 移除 `set_corner_brackets_enabled(True)`；`tests/test_widgets/test_companion_bar.py` 更新 `test_inspection_actions_are_shared_and_restore_on_restart` 为仅验证现行有效开关；`tests/test_widgets/test_custom_feature_icons_and_toolbar.py` 移除 `view.corner_brackets_action` 图标检查。
- [ ] 4.3 补充退役与兼容回归测试：验证预置 `QSettings` 键 `dense_visual_inspection/corner_brackets=true` 与 `dense_visual_inspection/hover_spotlight=true` 启动主窗口时无报错、菜单与 `Companion Bar` 无四角括号入口、未选中及退隐矩形绘制完整四边、且 `hover_spotlight` 正常恢复。

## 5. 验证、文档同步与收尾

- [ ] 5.1 在 `x-anylabeling-cu12` 环境运行受影响测试目录（`tests/test_canvas`、`tests/test_widgets` 中相关用例，排除 `test_toolbar_layout.py` 与 `test_pointcloud`），对真窗口用例使用 `-vv -o faulthandler_timeout=30` 及外层超时，确认全部通过且无配置写保护违例。
- [ ] 5.2 运行 `black --check .` 与 `flake8` 检查代码风格，运行 `openspec validate retire-corner-brackets --strict` 确认 OpenSpec 校验通过。
- [ ] 5.3 新建 `docs/custom_changes/<YYYY-MM-DD>-retire-corner-brackets.md` 并在 `docs/custom_changes/README.md` 登记新 `CUSTOM-xxx` 编号；在 `docs/custom_changes/2026-12-01-dense-visual-inspection.md`、`docs/custom_changes/2026-12-02-custom-feature-icons-and-toolbar.md` 及 `openspec/changes/add-dense-visual-inspection/` 相关说明中标注四角括号框已退役；同步更新 `openspec/PENDING_TASKS.md` 与 `docs/version-management/操作记录.md`。
