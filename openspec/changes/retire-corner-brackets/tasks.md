## 1. 核对起点与影响面

- [ ] 1.1 实施开工前复核工作分支 `codex/4.2.1/retire-corner-brackets`、起点提交 `23515fc8`（基于 `codex/4.2.1/selection-category-stats`，含 CUSTOM-136 批次 3 与 `6dda128b` 自定义图标；`23515fc8` 比本地集成目标 `codex/4.2.1-baseline-organization` `1cb02b4a` 多 21 个前置提交）及工作区无关未提交文件归属。核对起点已知验证范围：前置功能验证记录见 `docs/custom_changes/2026-12-01-dense-visual-inspection.md`（CUSTOM-136 批次 3 定向 48 项与两份真实样本验收）、`docs/custom_changes/2026-12-02-selection-category-stats.md`（CUSTOM-139 专项 13 项与人工核实）及 `docs/custom_changes/2026-12-02-custom-feature-icons-and-toolbar.md`（CUSTOM-140 `6dda128b` 离屏专项 23 项与用户实测），并明确 `23515fc8` 为纯文档提交、本身未重新运行产品测试。
- [ ] 1.2 使用 Serena `s.lsp` 与全仓 `rg` 复核 `corner_brackets`、`_rectangle_brackets`、`_uses_corner_brackets`、`Corner Brackets`、`scan.svg` 及图标名 `scan` 的全部引用，确认无新增或遗漏消费者。

## 2. 移除画布与形状的四角括号渲染逻辑（与第 3.1–3.2、第 4 节同一可运行批次提交）

- [ ] 2.1 在 `anylabeling/views/labeling/shape.py` 移除 `Shape._rectangle_brackets` 方法，移除 `Shape._paint_dimmed` 与 `Shape.paint` 的 `corner_brackets` 参数、docstring 说明及四角括号渲染分支。
- [ ] 2.2 在 `anylabeling/views/labeling/widgets/canvas.py` 移除 `corner_brackets_enabled`、`set_corner_brackets_enabled`、`_uses_corner_brackets`，以及 `_paint_dimmed_shapes`、`paintEvent`（含 `show_masks` 跳过逻辑与 `shape.paint` 调用）中的所有四角括号接线。须与 `3.1`、`3.2` 及第 4 节测试在同一可运行提交批次内完成，避免主窗口或独立工具栏引用已删除方法/动作导致中断。

## 3. 移除菜单、独立工具栏入口与专属资源

- [ ] 3.1 在 `anylabeling/views/labeling/label_widget.py` 移除 `self.corner_brackets_action` 注册，保留 `_add_inspection_view_action` 与 `self.hover_spotlight_action`（与 `2.2`、`3.2` 同一可运行批次提交）。
- [ ] 3.2 在 `anylabeling/views/labeling/widgets/companion_bar.py` 从 `FilterBar` 的 `inspection_controls` 中移除 `view.corner_brackets_action`，保留 `view.hover_spotlight_action` 及其布局（与 `2.2`、`3.1` 同一可运行批次提交）。
- [ ] 3.3 清理专属图标与翻译资源（在 `3.1` 移除 `icon="scan"` 后独立或随核心批次提交）：清理前同时检索 `scan.svg` 路径与 `scan` 资源名（含 `new_icon("scan")`、字符串及 `resources.qrc`）确认零其他消费者；删除 `anylabeling/resources/images/toolbar/scan.svg`、`anylabeling/resources/resources.qrc` 中对应条目及 `anylabeling/resources/translations/zh_CN.ts` 中的 `Corner Brackets` 词条；在 `x-anylabeling-cu12` 环境运行 `scripts/compile_languages.py` 重编 `resources.py` 与 `.qm`，核对 `git diff` 仅包含预期资源/词条差异，并结合 `tests/test_widgets/test_custom_feature_icons_and_toolbar.py` 验证其余自定义功能图标非空有效。

## 4. 清理测试与补充兼容回归（随核心移除批次同步更新）

- [ ] 4.1 在 `tests/test_canvas/test_dimmed_shapes.py` 移除 3 个纯四角括号专属用例（`test_corner_brackets_leave_middle_blank_and_keep_full_edge_hit`、`test_rectangle_corner_arms_are_clamped`、`test_corner_brackets_stay_bracketed_when_dimmed_by_filter_or_spotlight`），确认视觉退隐与悬停聚光灯用例保持完整。
- [ ] 4.2 更新共用测试：`tests/test_canvas/test_rectangle_edge_migration.py` 移除 `set_corner_brackets_enabled(True)` 并保留悬停矩形边预选与拖边断言；`tests/test_widgets/test_companion_bar.py` 更新 `test_inspection_actions_are_shared_and_restore_on_restart` 为保留 `hover_spotlight_action` 双向同步与重启恢复断言；`tests/test_widgets/test_custom_feature_icons_and_toolbar.py` 移除 `view.corner_brackets_action` 图标检查并保留其余自定义图标与顶部工具栏布局断言。
- [ ] 4.3 补充退役与兼容回归测试，逐项覆盖 `corner-brackets-retirement` 规格场景：1）预置 `QSettings` 键 `dense_visual_inspection/corner_brackets=true` 与 `dense_visual_inspection/hover_spotlight=true` 启动主窗口无报错弹窗、`View` 菜单与 `Companion Bar` 无四角括号入口、`hover_spotlight` 正确恢复且双端同步（结合 `test_inspection_actions_are_shared_and_restore_on_restart`），且旧 `corner_brackets` 键按静默兼容设计保持不被主动删改、不破坏同组有效键；2）分别验证未选中矩形（含 `show_masks=True`）、多标签筛选导致的退隐矩形、以及悬停聚光灯导致的退隐矩形均绘制完整四边轮廓；3）矩形边预选与一步拖边由 `test_rectangle_edge_migration.py` 覆盖验证。

## 5. 验证、文档同步与交付收尾

- [ ] 5.1 在 `x-anylabeling-cu12` 环境执行分级回归（真窗口用例使用 `-vv -o faulthandler_timeout=30` 及外层硬超时，严守配置写保护）：1）专项回归组合（`tests/test_canvas/test_dimmed_shapes.py`、`tests/test_canvas/test_rectangle_edge_migration.py`、`tests/test_widgets/test_companion_bar.py`、`tests/test_widgets/test_custom_feature_icons_and_toolbar.py`、`tests/test_labeling/test_shape_filter.py`）须全部通过、零新增失败；2）目录回归（`tests/test_canvas/`、`tests/test_labeling/`、`tests/test_widgets/`，排除 `test_toolbar_layout.py` 与 `test_pointcloud`）若出现既有基线失败（参照 `reports/dense_visual_inspection_20261201/REPORT.md` 批次 3 基线），须在起点 `23515fc8` 用相同命令对照复现，分别记录实际复现的基线失败与本次新增失败（门禁：本次新增失败 = 0）。
- [ ] 5.2 静态与规格检查：本次改动的所有 Python 源码文件须通过 `black --check` 且 `flake8` 零新增告警（核对 `Shape.paint` 复杂度持平或下降）；若运行全仓 `black --check .` 与 `flake8`，须在起点 `23515fc8` 用相同命令对照记录既有差异与告警，确认本次零新增问题；运行 `openspec validate retire-corner-brackets --strict` 确认通过。
- [ ] 5.3 执行既定规格同步路径并补充历史交叉链接：本变更保持 `New Capabilities: corner-brackets-retirement`、`Modified Capabilities: 无`（不走主规格 `REMOVED`/`MODIFIED` 路径）。实施收尾时，直接更新未归档旧规格 `openspec/changes/add-dense-visual-inspection/specs/dense-visual-inspection/spec.md` 两处冲突条款（`### Requirement: 矩形四角括号渲染模式（Corner Brackets）` L29-L40 与 `### Requirement: 视图开关入口与设置持久化` L56-L61 中的四角括号要求），标注已由 `retire-corner-brackets` 退役并固定归档顺序——后续归档 `add-dense-visual-inspection` 时须剔除已退役的四角括号条款，并在归档后核对 `openspec/specs/` 主规格与 `corner-brackets-retirement` 无冲突。同时在 `openspec/changes/add-dense-visual-inspection/`（`proposal.md`/`design.md`）与 `openspec/changes/stabilize-rectangle-hover-selection/`（`proposal.md` L41、`design.md` L60、`tasks.md` L7）添加退役交叉链接，保留原验收记录与既有勾选不动。
- [ ] 5.4 完成本地最小批次提交与台账收尾（本地交付完成门槛）：每次提交前核对 `git status` 与 `git diff --cached` 确保不混入工作区其他未提交文件；更新 `docs/custom_changes/2026-12-03-retire-corner-brackets.md`（`CUSTOM-141`，状态从「方案」更新为实际验证状态并补齐实现提交号）、`docs/custom_changes/README.md`、`docs/custom_changes/2026-12-01-dense-visual-inspection.md`、`docs/custom_changes/2026-12-02-custom-feature-icons-and-toolbar.md`、`openspec/PENDING_TASKS.md` 与 `docs/version-management/操作记录.md`，分别登记本地提交号、远端推送状态、合入目标实际状态，以及验证范围、基线对照结果与测试未覆盖项。
- [ ] 5.5 远端推送、开 PR 与合入检查（独立于本地交付，仅在用户分别明确授权后执行并登记）：本地验收完成 `1.1`–`5.4` 即可独立交付；获授权执行推送、开 PR 或合入时，须先核对目标分支 `codex/4.2.1-baseline-organization` 当前 HEAD 及 `23515fc8` 领先的 21 个前置提交是否已进入目标——若尚未进入，先向用户确认获准的合入范围（如先集成前置链或调整 PR base），再核对实际提交列表、变更文件范围与目标分支上的验证结果，并在 `docs/version-management/操作记录.md` 分别登记推送、PR 与合入实际状态。
