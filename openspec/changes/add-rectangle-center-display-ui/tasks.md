## 1. 配置模型与图例数据支持

- [ ] 1.1 在 `RectangleCenterPreferences` 补充 `legend: bool = False` 开关及向后兼容解析校验，覆盖 RCD-05。
- [ ] 1.2 在 `RectangleCenterMarkers` 实现 `legend_entries(shapes)`，按当前图像普通矩形去重生成 `(label, symbol, color)` 图例条目，覆盖 RCD-04。

## 2. 配置管理弹窗（RectangleCenterDisplayDialog）

- [ ] 2.1 实现配置管理弹窗界面：图标尺寸调节（`symbol_size`）、选中/悬停显示轮廓开关、类别预设表格（增删行、符号下拉实时图标预览、颜色选择与清除重置），覆盖 RCD-01、RCD-02。
- [ ] 2.2 接入配置校验（空白/重复类别名、非法颜色格式）与原子保存回调，保存失败时提示错误并保留原有状态，覆盖 RCD-03。

## 3. 图标图例面板（RectangleCenterLegend）与主界面集成

- [ ] 3.1 实现单行紧凑可滚动的 `RectangleCenterLegend` 控件并挂载到 `LabelingWidget` 布局中，接入切图、标注增删/编辑及配置变更时的自动刷新，覆盖 RCD-04、RCD-05。
- [ ] 3.2 在 `LabelingWidget` 的 `View` 菜单接入「矩形中心显示管理器」入口与「矩形中心图例」可勾选开关，完成配置持久化与菜单状态同步，覆盖 RCD-01、RCD-05。

## 4. 翻译、测试与交付验收

- [ ] 4.1 补充菜单、弹窗及图例的中文翻译文本（若更新 `.ts`/`.qrc` 则运行 `scripts/compile_languages.py`）。
- [ ] 4.2 在 `tests/test_canvas/test_rectangle_center_display.py` 补充弹窗编辑/校验/保存失败、图例去重/切图刷新及菜单持久化测试，覆盖 RCD-01 至 RCD-05。
- [ ] 4.3 运行受影响目录测试、`black --check`、`flake8`，更新 `docs/custom_changes/2026-12-02-rectangle-center-display.md`（CUSTOM-137）与版本操作记录。
