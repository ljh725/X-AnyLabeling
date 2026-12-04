# CUSTOM-143：信息与筛选中心（Info & Filter Hub）升级（更名、单图统计直筛、选区统计内移与宽窄自适应布局）

- 状态：已实现待验证（真实窗口与双屏验收待完成）
- 功能分类：原功能增强 + 新增本地能力（基于 `CUSTOM-135` 独立窗口与 `CUSTOM-139` 选区统计演进）
- 创建日期、最后更新日期：2026-12-03（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1；工作分支 `codex/4.2.1/refactor-info-filter-hub` 建立自 `ab0e3a66`（`codex/4.2.1/move-hover-spotlight-to-top-toolbar`），计划集成目标为 `codex/4.2.1-baseline-organization`（开工时位于 `1cb02b4a`，`ab0e3a66` 领先其 27 个前置提交）。
- 实现提交 / PR：`c2d93d5e` 纯统计与筛选底座，`56b3d489` Hub 窗口、主窗口接入、翻译和测试。本地提交已创建。
- 工作区已有修改、前置依赖：
  - 前置依赖：`CUSTOM-135`（独立工具栏窗口）、`CUSTOM-136`（多标签筛选与视觉退隐）、`CUSTOM-139`（选中对象类别统计）、`CUSTOM-141`（四角括号框退役）、`CUSTOM-142`（悬停聚光按钮移入顶部工具栏）。
  - 开工时工作区存在其他未提交文件（`.gitignore`、`AGENTS.md`、`docs/development/`、`docs/version-management/2026-12-02-github-sync-reply.md`、`github_sync_troubleshooting_2026-12-01.md`、`reports/`、`x-anyling长期开发任务.md`），均不属于本项，已原样保留。

## 问题与目标

- **背景与原行为**：现有独立窗口仍以英文 `"Companion Bar"` 展示且无中文翻译，缺少当前图片级对象/类别×形状/`group_id` 统计与快速筛选入口，框选统计在分离态下仍挤在右下角状态栏且超过 6 类被截断，新增统计后面板同屏堆叠易拥挤。
- **目标行为**（对应总体蓝图 [2026-12-03-info-filter-hub-and-overview-design.md](../../openspec/2026-12-03-info-filter-hub-and-overview-design.md) 批次 1）：
  1. 用户可见名称统一改为 **`Info & Filter Hub` / `信息与筛选中心`**，`QSettings` 切换为 `info_filter_hub/*`（不兼容旧 `companion_bar/*` 键）。
  2. 顶部 `FilterBar` 右侧新增「数据集总览」按钮，下方新增常驻单行摘要条（`对象 可见/总数 · 类别数 · 有效组数 · 已选数`）。
  3. 新增「单图统计」面板（对象总数/可见数、按数量降序 `类别 × 动态 shape_type`、全图 `shape_type` 总计、非空 `group_id` 滚动列表 + `未分组`，不生成空组；支持 `>500` 对象 `50 ms` 防抖），支持点击统计项激活 `stats_filter` 并与 `FilterBar` 按逻辑 AND 合成（复用 `dim/hide`、反选隔离、一键清除联动、切图自动重置）。
  4. Hub 弹出态将框选类别统计从右下角状态栏迁入内部「当前选区统计」面板（取消 6 类截断、按数量降序、空选固定占位 `未选中对象`）；单屏未弹出态及关闭归还后主窗口右下角保持原状不变。
  5. 默认尺寸 `1150 × 720`（逻辑像素，小屏安全截断），主内容区按 `980 px / 1020 px` 逻辑像素回差在「宽屏左右并排一页（`~60% : 40%`）」与「窄窗 `操作 | 统计` 双页签」之间无损切换，不销毁重建控件并完整保护 `QSplitter` 比例。
- **非目标范围**：不修改单屏未弹出态主窗口行为；不重命名内部源码模块名/类名；不在本批次修改 `OverviewDialog` 内部实现（归属后续总览批次 2/3）。

## 修改位置与方法

| 文件 / 函数 | 原行为 | 实施后的行为 | 迁移注意事项 |
| --- | --- | --- | --- |
| `anylabeling/views/labeling/image_shape_stats.py` | 无 | 纯函数计算当前图多维统计与全量降序选区类别统计 | 使用 `None` 区分空标签哨兵与字面量 `"(Unlabeled)"` |
| `anylabeling/views/labeling/shape_filter.py` | 仅支持 `labels` + `gid` + `invert` | 新增 `StatsFilterCriteria` 并在 `resolve_shape_display` 实现与 `FilterBar` 的 AND 合成及反选隔离 | 保持纯函数签名向后兼容 |
| `anylabeling/views/labeling/widgets/companion_bar.py` | `"Companion Bar"`、`companion_bar/*`、纯多列面板 + 右下角选区状态 | 更名文案与 `info_filter_hub/*`、总览按钮、常驻摘要条、统计区双面板、点击筛选信号、`980/1020 px` 自适应布局与分割条缓存 | 切换至页签态前须先保存 `outer_splitter` 有效比例 |
| `anylabeling/views/labeling/label_widget.py`、`anylabeling/views/mainwindow.py` | 读写 `companion_bar/open` | 以 `info_filter_hub/open` 保存和恢复打开状态，接入统计筛选、刷新防抖与选区统计；Hub 和 View 菜单共用原有总览动作 | 切图或关闭 Hub 时清除统计项筛选，顶部类别筛选按原设置保留 |
| `anylabeling/resources/translations/zh_CN.ts` 及编译资源 | 无 `Companion Bar` / `Info & Filter Hub` 中文词条 | 补齐简体中文翻译并用 `scripts/compile_languages.py` 重编 `resources.py` 与 `zh_CN.qm` | 严禁手改 `resources.py` |

详细提案、架构决策、验收规格与 18 项任务清单见 OpenSpec 变更：[proposal.md](../../openspec/changes/refactor-info-filter-hub/proposal.md) · [design.md](../../openspec/changes/refactor-info-filter-hub/design.md) · [spec.md](../../openspec/changes/refactor-info-filter-hub/specs/info-filter-hub/spec.md) · [tasks.md](../../openspec/changes/refactor-info-filter-hub/tasks.md)。

## 兼容与数据影响

- **标注文件格式**：无影响，不读写或改动标注 JSON 字段。
- **配置持久化**：使用独立命名空间 `info_filter_hub/*`（存量 5 类键沿用机制 + 新增 `outer_splitter` 与 `active_tab`），静默忽略旧 `companion_bar/*` 键。
- **性能与防抖**：常规 `0 ms` 事件循环合并，单图 `>500` 对象时切换 `50 ms` 防抖合并。
- **受影响既有测试**：`tests/test_widgets/test_companion_bar.py`、`tests/test_widgets/test_custom_feature_icons_and_toolbar.py`、`tests/test_labeling/test_selection_category_stats_integration.py`、`tests/test_labeling/test_shape_filter.py`。

## 验证

- 纯统计与筛选底座通过 21 项测试和 292 项子测试。
- 五个专项文件通过 60 项测试和 292 项子测试，覆盖中英文命名、旧键忽略、分割比例与页签恢复、组合筛选、选区统计，以及统计编辑和历史回放。
- `tests/test_widgets/`、`tests/test_labeling/` 和 `tests/test_canvas/` 目录回归共 1230 项通过、69 项失败。与 `ab0e3a66` 逐项对照并隔离复跑亮度节流用例后，69 项均已在起点复现。验证范围排除 `test_toolbar_layout.py` 和 `test_pointcloud/`。
- 500 对象的主窗口统计刷新回调测量 50 次，中位数 3.33 ms，P95 5.28 ms，最大 5.59 ms。计入 Qt 事件与绘制时，P95 为 16.74 ms，最大 22.86 ms。
- 编译前后核对 733 项 Qt 资源，内容变化仅涉及 `zh_CN.qm`。`black --check` 与 `openspec validate refactor-info-filter-hub --strict` 通过，`flake8` 的 6 条告警均能在起点复现。
- 真实窗口拖拽、双屏定位与统计点击体验由用户独立验收。远端推送、PR 和合入 `codex/4.2.1-baseline-organization` 由用户明确授权后执行。
- [验证记录](../../reports/info_filter_hub_20261203/REPORT.md)

## 迁移与回退

- 按纯数据与筛选底座、Hub 界面与接入、规格和台账三批提交。回退时按提交的逆序执行 `git revert`。
- 按 `add-detached-companion-bar`、`add-selection-category-stats`、`refactor-info-filter-hub` 的顺序归档，最后将 Hub 的现行行为同步到主规格。

## 后续修订

| 日期 | 原因 | 实际改动 / 提交 | 验证结果 |
| --- | --- | --- | --- |
| 2026-12-03 | 完成 5 轮需求锁稿与设计评审闭环后，建立批次 1 工作分支并落盘 OpenSpec 方案（未实施代码） | 新建分支 `codex/4.2.1/refactor-info-filter-hub`，落盘总体蓝图与 `openspec/changes/refactor-info-filter-hub/`、本记录及台账 | `openspec validate refactor-info-filter-hub --strict` 通过；未实施业务代码 |
| 2026-12-03 | 实施信息与筛选中心 | `c2d93d5e`、`56b3d489` | 60 项专项测试、292 项子测试通过 |
