## 1. 三级对象匹配与快照单图增量更新底座（可独立验证批次 1）

- [x] 1.1 实施开工前确认前置变更 `upgrade-overview-multiview-filter` 已就位，从对应已保存节点建立独立工作分支 `codex/4.2.1/add-overview-jump-and-selection` 并核对无关未提交文件；使用 Serena `s.lsp` 复核 `Canvas.select_shapes`、`LabelingWidget.may_continue`、`LabelingWidget.load_file`、`scroll_area` 及 `_temp_exempt_shapes` 接口。
- [x] 1.2 在 `anylabeling/views/labeling/utils/dataset_scan.py` 实现三级对象匹配纯函数 `match_shapes_in_canvas(records, canvas_shapes)`（① 非空 `xanylabeling_shape_id` 精确匹配 → ② `shape_index + label + shape_type + points_signature` 校验 → ③ 同图 `label + shape_type + 坐标容差` 回退，并以已消费实例集合保证同坐标重复框逐一独立命中，未命中返回明确缺失计数而不按旧序号盲选）。
- [x] 1.3 在 `dataset_scan.py` 实现单图增量扫描与替换函数 `scan_single_image_record(...)` 及 `DatasetScanSnapshot.with_replaced_image(...)`，支持仅替换单张 `ImageScanRecord` 并重算快照统计。
- [x] 1.4 新增单元测试 `tests/test_labeling/test_overview_shape_matching.py`，覆盖有 `shape_id` 改位置命中、无 `shape_id` 删前序框导致序号前移后的几何回退命中、两个完全重合重复框同时批量命中、目标框已删除或改类后的安全熔断不误选、以及单图增量替换前后统计一致性。

## 2. 主窗口定位协调、遮蔽豁免与视口最小平移（与第 3 节同一可运行批次提交）

- [x] 2.1 在 `anylabeling/views/labeling/label_widget.py` 新增协调方法 `jump_and_select_from_overview(image_path, target_records=())`：跨图时先执行 `self.may_continue()`（取消则中止返回），按需调用 `self.load_file(image_path)`；若 `target_records` 非空且画布处于绘制态则调用 `self.toggle_draw_mode(edit=True)` 切回编辑态。
- [x] 2.2 在 `jump_and_select_from_overview` 中接入三级匹配与筛选遮蔽解除：对匹配到的目标 `Shape` 解除手动隐藏并加入 `_temp_exempt_shapes` 刷新可见性（防止 `Canvas.select_shapes` 因 `is_dimmed` 过滤丢弃目标框），随后调用 `self.canvas.select_shapes(matched_shapes)` 同步画布与 `label_list` 选中态，对未命中情况返回结构化状态以触发提示。
- [x] 2.3 在 `label_widget.py` 实现保持当前缩放倍率的视口可见性保障辅助方法：计算已选目标联合包围盒在画布控件坐标系的位置，仅当其完全位于 `scroll_area.viewport()` 可见矩形之外时调用 `scroll_area.ensureVisible(...)`（带合理边距）执行最小平移，已在视野内或跨图常规加载已在视野内时不额外改动缩放倍率与滚动位置。

## 3. OverviewDialog 跳转交互、批量选中与「刷新当前图」接入（随第 2 节同一可运行批次提交）

- [x] 3.1 在 `anylabeling/views/labeling/widgets/overview_dialog.py` 升级双击处理：「图片统计」双击行调用 `jump_and_select_from_overview(image_path)`；「对象明细」双击单行传入该单条 `ShapeScanRecord` 执行跳转并选中单个对象；确认方向键移动当前行不触发跳转。
- [x] 3.2 在 `overview_dialog.py` 为「对象明细」启用 `ExtendedSelection` 整行多选，新增「跳转并选中」按钮并绑定表格焦点下的 `Enter / Return` 快捷键：所选多行属同一图片时批量传入全部 `ShapeScanRecord` 一次性选中，跨多张图片时弹出提示拦截，无选中行时禁用按钮。
- [x] 3.3 在 `overview_dialog.py` 顶部工具栏新增「刷新当前图」按钮：检查主窗口当前图片是否在快照列表内，若画布存在 `dirty` 未保存修改则先经 `may_continue()` 处理保存确认，随后单图重读磁盘 JSON 调用 `with_replaced_image` 增量更新三页签模型，保留当前激活页签、筛选条件、排序状态与滚动位置。
- [x] 3.4 在 `anylabeling/resources/translations/zh_CN.ts` 补齐「跳转并选中」、「刷新当前图」、跨图多选拦截提示与目标已变更刷新提示等简体中文词条，并在 `x-anylabeling-cu12` 环境运行 `scripts/compile_languages.py` 重编资源产物。

## 4. 隔离集成测试与交付收尾

- [x] 4.1 新增 `tests/test_widgets/test_overview_jump_selection.py`，覆盖 `overview-jump-and-selection` 规格全场景：1）图片统计双击切图与对象明细双击单框选中；2）同图多选按 `Enter`/按钮批量选中（含重合框）及跨图多选拦截、上下方向键不误跳；3）未保存修改点取消中止跳转；4）非模态删框后序号偏移防误选与已删框安全提示；5）画布开启退隐/隐藏筛选时跳转目标自动豁免可见并选中；6）放大 300% 下同图跳视野外对象保持 300% 缩放并自动平移可见、视野内对象不抖动；7）「刷新当前图」单图增量更新且保留筛选排序。
- [x] 4.2 在 `x-anylabeling-cu12` 环境执行分级回归（真窗口测试附 `-vv -o faulthandler_timeout=30` 及外层硬超时，严守 `.tmp/` 配置写保护）：专项测试全绿，受影响目录（`tests/test_labeling/`、`tests/test_widgets/`、`tests/test_canvas/`，排除 CI 排除项）对照起点零新增失败。
- [x] 4.3 运行 `black --check`、`flake8`（零新增告警）与 `openspec validate add-overview-jump-and-selection --strict`；更新对应 `CUSTOM-145` 记录、`docs/custom_changes/README.md`、`openspec/PENDING_TASKS.md` 与 `docs/version-management/操作记录.md`，按最小可运行批次完成本地提交（远端推送、PR 与合入待用户明确授权）。
