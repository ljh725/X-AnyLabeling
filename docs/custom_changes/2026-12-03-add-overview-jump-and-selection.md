# CUSTOM-145：数据集统计总览精准跳转选中、批量定位与单图增量刷新

- 状态：方案（未实施代码）
- 功能分类：新增本地能力 + 原功能交互闭环（基于 `CUSTOM-144` 非模态统计总览底座扩展）
- 创建日期、最后更新日期：2026-12-03（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1；规划落盘于分支 `codex/4.2.1/refactor-info-filter-hub`，代码实施时从包含 `CUSTOM-144` 实现的已保存节点新建独立工作分支 `codex/4.2.1/add-overview-jump-and-selection`，计划集成目标为 `codex/4.2.1-baseline-organization`。
- 实现提交 / PR：无
- 工作区已有修改、前置依赖：
  - 强依赖 `CUSTOM-144`（`upgrade-overview-multiview-filter` 非模态窗口与 `DatasetScanSnapshot` 身份签名快照）、`CUSTOM-132`（`xanylabeling_shape_id` 身份规则）与 `CUSTOM-136`（画布筛选退隐 `_temp_exempt_shapes` 机制）。

## 问题与目标

- **背景与原行为**：原生总览双击对象明细行仅调用 `load_file` 加载图片，不在画布选中对应对象，不支持同图多异常框批量选中，且在非模态边看边改场景下存在未保存修改丢失、序号偏移误选、筛选退隐态无法选中、放大后目标落在视野外以及修完单图需全库重扫的痛点。
- **目标行为**（对应总体蓝图 [2026-12-03-info-filter-hub-and-overview-design.md](../../openspec/2026-12-03-info-filter-hub-and-overview-design.md) 批次 3）：
  1. 「图片统计」双击切图；「对象明细」双击单行切图、切换编辑态并在画布与对象列表中精准选中该单个 `Shape`；表格上下方向键不自动切图。
  2. 「对象明细」支持多行选择，提供「跳转并选中」按钮（兼绑 `Enter/Return` 键）：同图多行一次性批量选中全部目标 `Shape`，跨图多选弹出提示拦截。
  3. 跨图跳转前执行 `may_continue()` 未保存检查；按「`xanylabeling_shape_id` → `shape_index + 签名` → 同图属性 + 坐标容差回退」三级匹配定位，目标已删改无法匹配时安全清空选区并提示刷新，绝不按过期序号静默误选；自动为被当前画布筛选退隐/隐藏的目标授予临时豁免以确保成功选中。
  4. 新增「刷新当前图」按钮，仅重读当前图片最新 JSON 增量替换内存快照中的单图记录并重算三页签，保留当前筛选与排序状态。
  5. 保持画布当前缩放倍率不变；当选中目标完全位于当前滚动视口之外时，自动执行最小滚动条平移使其进入可见区域。
- **非目标范围**：不支持方向键自动切图；不支持跨多张图片批量选中；不在跳转时自动放大画布缩放倍率。

## 修改位置与方法

| 文件 / 函数 | 原行为 | 计划改后行为 | 迁移注意事项 |
| --- | --- | --- | --- |
| `anylabeling/views/labeling/utils/dataset_scan.py` | 仅全量构建快照（`CUSTOM-144`） | 新增 `match_shapes_in_canvas` 三级匹配器与 `with_replaced_image` 单图增量替换 | 用已消费实例集合保证完全重合重复框逐一命中 |
| `anylabeling/views/labeling/label_widget.py` | 无总览对象定位与视口最小平移入口 | 新增 `jump_and_select_from_overview`（封装 `may_continue`、切编辑态、退隐豁免、`select_shapes` 及保持缩放下的视口外 `ensureVisible` 平移） | 注意 `Canvas.select_shapes` 会过滤 `is_dimmed` 对象，须先注入临时豁免 |
| `anylabeling/views/labeling/widgets/overview_dialog.py` | 仅基础双击 `load_file` | 接入单行双击选中、多选「跳转并选中」按钮/`Enter` 键、跨图拦截、「刷新当前图」与过期未命中提示 | `self.dirty` 未保存时刷新前先走保存确认 |
| `anylabeling/resources/translations/zh_CN.ts` 及编译资源 | 无相关交互提示翻译 | 补齐按钮与提示词条并运行 `scripts/compile_languages.py` 重编资源 | 严禁手改 `resources.py` |

详细提案、架构决策、验收规格与 14 项任务清单见 OpenSpec 变更：[proposal.md](../../openspec/changes/add-overview-jump-and-selection/proposal.md) · [design.md](../../openspec/changes/add-overview-jump-and-selection/design.md) · [spec.md](../../openspec/changes/add-overview-jump-and-selection/specs/overview-jump-and-selection/spec.md) · [tasks.md](../../openspec/changes/add-overview-jump-and-selection/tasks.md)。

## 兼容与数据影响

- **标注文件格式**：无影响；兼容含 `xanylabeling_shape_id` 的新标注与无 ID 的历史标注（走 Tier 2/3 签名与几何容差匹配）。
- **画布状态安全**：严格通过 `may_continue()` 保护未保存编辑，不篡改用户设定的缩放倍率。

## 验证

- **当前验证结果（方案阶段）**：
  - `openspec validate add-overview-jump-and-selection --strict` 通过（任务清单 `0/14`）。
  - 尚未修改业务代码，未运行产品 `pytest`、`black` 或 `flake8`。
- **实施阶段验收计划**：见 [tasks.md 第 4 节](../../openspec/changes/add-overview-jump-and-selection/tasks.md)（覆盖三级匹配、重合重复框多选、删框偏移防误选、退隐筛选下豁免选中、300% 缩放视口外平移可见及单图增量刷新）。

## 迁移与回退

- 须在 `CUSTOM-144` 合入或所在分支基础上实施；实施后可按本批次功能提交独立回退至纯浏览筛选态。

## 后续修订

| 日期 | 原因 | 实际改动 / 提交 | 验证结果 |
| --- | --- | --- | --- |
| 2026-12-03 | 按总体设计蓝图建立批次 3 OpenSpec 变更（未实施代码） | 新增 `openspec/changes/add-overview-jump-and-selection/`、本记录及台账登记 | `openspec validate add-overview-jump-and-selection --strict` 通过；未实施业务代码 |
