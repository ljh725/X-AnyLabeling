## Context

四角括号框功能随 `add-dense-visual-inspection`（CUSTOM-136）批次 3 引入，并在 CUSTOM-140 中补充了 `scan` 菜单图标。经符号级与全文核查，该功能高度内聚于以下 4 个源码文件与 2 类资源：

1. **渲染层**
   - `anylabeling/views/labeling/shape.py`：`Shape._rectangle_brackets()`、`Shape._paint_dimmed(..., corner_brackets=False)`、`Shape.paint(..., corner_brackets=False)`。
   - `anylabeling/views/labeling/widgets/canvas.py`：`Canvas.corner_brackets_enabled`、`Canvas.set_corner_brackets_enabled()`、`Canvas._uses_corner_brackets()`，以及 `_paint_dimmed_shapes` 与 `paintEvent`（含 `show_masks` 跳过逻辑与 `shape.paint` 调用）三处接线。
2. **界面与设置层**
   - `anylabeling/views/labeling/label_widget.py`：`self.corner_brackets_action = self._add_inspection_view_action(self.tr("Corner Brackets"), "corner_brackets", self.canvas.set_corner_brackets_enabled, icon="scan")`。
   - `anylabeling/views/labeling/widgets/companion_bar.py`：`FilterBar` 中 `inspection_controls` 布局里对 `view.corner_brackets_action` 的 `QToolButton` 挂载。
   - `QSettings` 持久化键：`dense_visual_inspection/corner_brackets`（由 `_add_inspection_view_action` 读写）。
3. **资源与翻译层**
   - 图标：`anylabeling/resources/images/toolbar/scan.svg` 并在 `resources.qrc` 注册；经核查全仓仅 `corner_brackets_action` 使用 `icon="scan"`（`scan-search` 与 `scan-text` 为独立 SVG 文件）。
   - 翻译：`anylabeling/resources/translations/zh_CN.ts` 含 `Corner Brackets` -> `四角括号框` 一处词条（其余语言 `.ts` 文件不含该词条）。

## Goals / Non-Goals

### Goals
- 彻底移除四角括号框的渲染逻辑、画布状态、菜单项、独立工具栏按钮及专属测试。
- 保证旧 `QSettings` 中即使残留 `dense_visual_inspection/corner_brackets=true`，应用仍可正常启动，且矩形始终按标准完整轮廓渲染（视觉退隐态和悬停聚光灯下的退隐矩形同样按完整细线绘制，不再断边）。
- 完整保留 `hover_spotlight_action`、`_add_inspection_view_action`、多标签集合筛选、视觉退隐态、完全共线兜底轮切与矩形边预选/拖边能力。
- 清理无其他调用者的图标与翻译词条，并通过仓库既有编译脚本重新生成 `resources.py` 与 `.qm`。

### Non-Goals
- 不修改或回退 `add-dense-visual-inspection` 中的多标签筛选、视觉退隐、悬停聚光灯、共线轮切或矩形边命中优化。
- 不修改标注 JSON 格式，也不主动迁移、清空或覆盖用户历史 `QSettings` 中的其他键。
- 不删除历史验证报告（`reports/dense_visual_inspection_20261201/`）及历史 Git 节点，仅在现行文档与台账中标注退役状态。

## Decisions

### 1. 定向移除而非整批回退 `add-dense-visual-inspection`
- **决策**：仅删除四角括号框相关符号、接线与资源，保留 `_add_inspection_view_action` 供 `hover_spotlight_action` 复用。
- **理由**：`add-dense-visual-inspection` 包含批次 1–3 多项持续使用的功能，且后续已有 `stabilize-rectangle-hover-selection`、CUSTOM-137/138/139/140 等提交叠加在相同文件上，定向移除风险最低、影响面最可控。

### 2. 旧 `QSettings` 键采用“静默忽略”策略
- **决策**：移除 `corner_brackets_action` 后，不再读取或写入 `dense_visual_inspection/corner_brackets`，也不在启动时调用 `settings.remove(...)` 强行改写用户配置。
- **理由**：与 `retired-review-data-compatibility` 保持一致——避免在只读或受写保护的配置场景触发额外持久化写入，同时确保旧配置无法激活已退役渲染分支。

### 3. `scan.svg` 图标与翻译资源按零消费者清理
- **决策**：实施前复核 `scan` 图标无动态或新增引用后，删除 `anylabeling/resources/images/toolbar/scan.svg` 及 `resources.qrc` 注册项，清理 `zh_CN.ts` 的 `Corner Brackets` 词条，并使用 `scripts/compile_languages.py` 重编资源，禁止手改 `resources.py`。
- **理由**：遵循仓库资源维护约定，避免遗留孤立图标资源或过期翻译词条。

### 4. 测试清理与兼容补测策略
- **决策**：
  - 删除 `tests/test_canvas/test_dimmed_shapes.py` 中 3 个纯四角括号专属用例。
  - 更新 `tests/test_canvas/test_rectangle_edge_migration.py`、`tests/test_widgets/test_companion_bar.py` 与 `tests/test_widgets/test_custom_feature_icons_and_toolbar.py`，移除对 `corner_brackets` 的调用与断言，保留其余核心断言。
  - 新增兼容回归测试：在隔离 `QSettings` 中预先写入 `dense_visual_inspection/corner_brackets=true` 与 `dense_visual_inspection/hover_spotlight=true` 后打开主窗口，验证 `View` 菜单与 `Companion Bar` 均无四角括号入口、`hover_spotlight` 正常恢复并双向同步、历史 `corner_brackets` 键保持静默忽略而不破坏同组其他键，且未选中矩形（含 `show_masks=True`）、多标签筛选退隐矩形与悬停聚光灯退隐矩形均绘制完整四边。

### 5. 提交批次边界（可运行最小批次）
- **决策**：
  - **批次 A（核心代码移除与测试更新，同一可运行提交）**：`shape.py`（2.1）、`canvas.py`（2.2）、`label_widget.py`（3.1）、`companion_bar.py`（3.2）以及测试更新与兼容补测（4.1–4.3）必须在同一可运行批次内完成，避免在删除 `Canvas.set_corner_brackets_enabled` 或 `LabelingWidget.corner_brackets_action` 后产生无法启动主窗口或 `CompanionBar` 的中间坏提交。
  - **批次 B（专属图标与翻译清理）**：在批次 A 移除 `icon="scan"` 与 `Corner Brackets` 引用之后（或与批次 A 合并），执行 `3.3` 删除 `scan.svg`、`resources.qrc` 注册项与 `zh_CN.ts` 词条并运行 `scripts/compile_languages.py` 重编资源产物。
  - **批次 C（规格同步与台账收尾）**：`5.3`–`5.4` 同步文档与台账。

### 6. 规格同步路径与归档顺序
- **决策**：保持本变更 `New Capabilities: corner-brackets-retirement`、`Modified Capabilities: 无`（因 `openspec/specs/` 中尚未存在 `dense-visual-inspection` 主规格，不走主规格 `REMOVED`/`MODIFIED` 路径）。实施收尾时，直接更新未归档旧规格 `openspec/changes/add-dense-visual-inspection/specs/dense-visual-inspection/spec.md` 的两处冲突条款（L29-L40 与 L56-L61），标注已由 `retire-corner-brackets` 退役；后续归档 `add-dense-visual-inspection` 时须剔除已退役条款，并在归档后核对 `openspec/specs/` 主规格与 `corner-brackets-retirement` 无冲突。

## Risks / Trade-offs

- **风险 1：`Shape.paint` / `Shape._paint_dimmed` 签名变更导致外部或测试传参 `TypeError`**
  - *缓解*：实施时使用 Serena `s.lsp.find_referencing_symbols` 与全仓 `rg` 复核 `corner_brackets` 关键字，确保所有调用方（生产代码与测试）同步清除。
- **风险 2：`Companion Bar` 布局在只剩 `hover_spotlight_action` 一个按钮时出现对齐或高度异常**
  - *缓解*：保留 `inspection_controls` 的 `QHBoxLayout` 与末尾 `addStretch(1)`，通过离屏 Qt 测试验证 `FilterBar` 控件数量、按钮状态同步及重启恢复。
- **风险 3：编译 `resources.py` / `.qm` 时误带入无关翻译或环境差异**
  - *缓解*：在 `x-anylabeling-cu12` 环境下运行仓库既有编译脚本，并检查 `git diff` 确认仅包含 `scan.svg` 与 `Corner Brackets` 相关变更。
