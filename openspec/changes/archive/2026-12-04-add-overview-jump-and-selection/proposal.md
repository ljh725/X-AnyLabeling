## Why

在批次 2（`upgrade-overview-multiview-filter`）完成统计总览的非模态化、后台扫描与三视角筛选排序后，用户在复杂预标注数据集上已经能够筛出异常图片与异常对象行，但从“筛出异常行”到“在画布中直接删改目标框并同步回总览”仍缺最后一公里的交互闭环：
1. **对象明细跳转不选中目标框**：现有双击仅调用 `load_file` 切图，在单图数十个重叠或密集目标中仍需肉眼重新寻找刚筛出的那个异常框；
2. **缺少同图多异常框一次性批量定位**：当同一张图片筛出多个越界类别或重复检出框时，无法多选后一次性在画布批量选中并一键删除/改类；
3. **非模态编辑后的缓存偏移与未保存风险**：总览保持非模态打开期间，用户在主画布增删改对象会导致旧扫描快照中的 `shape_index` 偏移，若直接按旧序号选中极易误选正常框；切图前若不检查未保存状态还会丢失修改，且改完单张图后若每次都全库重扫成本过高；
4. **放大视口下选中目标可能在视野外**：保持当前缩放比例跳转同图或大图对象时，若目标框位于当前滚动视口之外，仅高亮选中仍无法直接看到目标。

## What Changes

- **双击单行精准跳转选中与同图多行批量选中**：
  - 「图片统计」页签双击某行：经未保存保护检查后加载对应图片；
  - 「对象明细」页签双击某行：经未保存保护检查后加载对应图片，自动切换画布至编辑态（`edit=True`），并在主画布与对象列表（`label_list`）中精准选中该行对应的单个 `Shape`；
  - 「对象明细」页签启用 `ExtendedSelection` 多选，新增 **「跳转并选中」按钮（并绑定表格焦点下的 `Enter / Return` 键）**：当所选多行属于同一张图片时，切图并一次性批量选中全部匹配的目标 `Shape`；当所选多行跨越多张不同图片时，弹出提示并拒绝跳转；明确**不绑定**键盘上下方向键自动切图。
- **未保存保护、三级对象匹配防误选与筛选退隐豁免**：
  - 跨图跳转前必须调用主窗口 `may_continue()` 检查未保存修改（用户取消确认则中止跳转）；
  - 按三级策略定位 `canvas.shapes`：① 非空 `xanylabeling_shape_id` 精确匹配 → ② `shape_index + label + shape_type + points_signature` 校验 → ③ 同图 `label + shape_type + 坐标容差` 唯一回退查找；若因对象已被删改导致无法匹配，清空选区并提示用户点击「刷新当前图 / 重新扫描」，**严禁按过期序号静默选错对象**；
  - 选中前自动确保画布进入编辑模式，并对被当前画布筛选（`FilterBar` / `stats_filter`）退隐或隐藏的目标对象授予临时豁免/显式可见，避免 `Canvas.select_shapes` 因 `is_dimmed` 过滤掉目标对象。
- **「刷新当前图」单图增量同步**：
  - 在统计总览顶部工具栏新增「刷新当前图（Refresh Current Image）」按钮，仅重新解析当前主窗口打开图片对应的最新标注并增量替换 `DatasetScanSnapshot` 中的单图记录，毫秒级刷新三页签统计与排序筛选结果，无需重扫全库磁盘。
- **保持当前缩放倍率下的视口可见性平移保障**：
  - 跳转选中对象时**保持画布当前缩放倍率不变**（不自动放大，同图跳转不重置缩放）；当目标对象（或批量选中的联合包围盒）完全位于当前画布可视滚动区域之外时，仅调节滚动条执行最小平移使其进入视野。

## Capabilities

### New Capabilities

- `overview-jump-and-selection`：定义统计总览在非模态审核工作流下的双击单选跳转、同图多选批量跳转选中、`may_continue` 未保存保护、三级对象匹配与过期变更防误选、画布筛选退隐态选中保障、「刷新当前图」单图增量缓存更新、以及保持缩放下的视口外最小平移可见契约。

### Modified Capabilities

- 无（前置批次 `upgrade-overview-multiview-filter` 尚未归档至 `openspec/specs/`，主规格目录中无对应主规格文件；本变更在其快照与模型底座上做增量扩展）。

## Non-Goals

- 不支持在总览表格中按键盘上下方向键自动触发切图或画布选中。
- 不支持跨多张图片的选中行一次性执行批量画布选中或跨图批量删除。
- 不在跳转选中时自动放大画布改变用户当前缩放倍率。
- 不在用户尚未保存画布修改时自动把未落盘草稿静默写回磁盘（未保存时如点「刷新当前图」，优先读取当前画布内存态或明确提示先保存）。

## Impact

- **前置依赖**：强依赖批次 2 `openspec/changes/upgrade-overview-multiview-filter`（非模态 `OverviewDialog`、`DatasetScanSnapshot`、`ShapeScanRecord` 身份签名字段及 `ShapeDetailsTableModel/Proxy`）；若批次 1 `refactor-info-filter-hub` 已合入，与 `stats_filter` 的临时豁免机制自然协同。
- **生产代码**：
  - 扩展快照增量更新与匹配器：`anylabeling/views/labeling/utils/dataset_scan.py`（新增单图记录增量替换函数 `replace_image_record` 与三级 `Shape` 匹配纯函数 `match_shapes_in_canvas`）
  - 扩展总览交互：`anylabeling/views/labeling/widgets/overview_dialog.py`（接入双击跳转选中、`ExtendedSelection` +「跳转并选中」按钮/`Enter` 快捷键、跨图多选拦截提示、「刷新当前图」按钮及过期未命中提示）
  - 扩展主窗口定位与视口接口：`anylabeling/views/labeling/label_widget.py`（新增协调入口如 `jump_and_select_from_overview()`：封装 `may_continue`、按需切图、切换编辑态、筛选退隐临时豁免、`select_shapes` 同步与保持缩放下的滚动视口最小平移保障）
- **翻译与资源**：`anylabeling/resources/translations/zh_CN.ts` 及通过 `scripts/compile_languages.py` 重新编译生成的资源产物。
- **测试**：新增/扩展 `tests/test_labeling/test_overview_shape_matching.py` 与 `tests/test_widgets/test_overview_jump_selection.py`。
- **版本与分支基线**：
  - 规划基于总体设计蓝图 [2026-12-03-info-filter-hub-and-overview-design.md](../../2026-12-03-info-filter-hub-and-overview-design.md) 批次 3，代码实施时从包含批次 2 实现的已保存节点建立独立工作分支 `codex/4.2.1/add-overview-jump-and-selection`，计划合入目标为 `codex/4.2.1-baseline-organization`。
