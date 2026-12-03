# CUSTOM-143：信息与筛选中心（Info & Filter Hub）升级（更名、单图统计直筛、选区统计内移与宽窄自适应布局）

- 状态：方案（未实施代码）
- 功能分类：原功能增强 + 新增本地能力（基于 `CUSTOM-135` 独立窗口与 `CUSTOM-139` 选区统计演进）
- 创建日期、最后更新日期：2026-12-03（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1；工作分支 `codex/4.2.1/refactor-info-filter-hub` 建立自 `ab0e3a66`（`codex/4.2.1/move-hover-spotlight-to-top-toolbar`），计划集成目标为 `codex/4.2.1-baseline-organization`（开工时位于 `1cb02b4a`，`ab0e3a66` 领先其 27 个前置提交）。
- 实现提交 / PR：无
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

| 文件 / 函数 | 原行为 | 计划改后行为 | 迁移注意事项 |
| --- | --- | --- | --- |
| `anylabeling/views/labeling/image_shape_stats.py`（拟新增） | 无 | 纯函数计算当前图多维统计与全量降序选区类别统计 | 保持零 Qt 依赖，区分空标签哨兵与字面量 `"(Unlabeled)"` |
| `anylabeling/views/labeling/shape_filter.py` | 仅支持 `labels` + `gid` + `invert` | 新增 `StatsFilterCriteria` 并在 `resolve_shape_display` 实现与 `FilterBar` 的 AND 合成及反选隔离 | 保持纯函数签名向后兼容 |
| `anylabeling/views/labeling/widgets/companion_bar.py` | `"Companion Bar"`、`companion_bar/*`、纯多列面板 + 右下角选区状态 | 更名文案与 `info_filter_hub/*`、总览按钮、常驻摘要条、统计区双面板、点击筛选信号、`980/1020 px` 自适应布局与分割条缓存 | 切换至页签态前须先保存 `outer_splitter` 有效比例 |
| `anylabeling/views/labeling/label_widget.py` | 读写 `companion_bar/open`，无单图统计与 `_stats_filter` | 切换 `info_filter_hub/open`，挂载 `_stats_filter` 清除/切图钩子、防抖统计刷新与弹出态选区统计分流 | 外科手术式薄接入，不重命名既有方法符号 |
| `anylabeling/resources/translations/zh_CN.ts` 及编译资源 | 无 `Companion Bar` / `Info & Filter Hub` 中文词条 | 补齐简体中文翻译并用 `scripts/compile_languages.py` 重编 `resources.py` 与 `zh_CN.qm` | 严禁手改 `resources.py` |

详细提案、架构决策、验收规格与 18 项任务清单见 OpenSpec 变更：[proposal.md](../../openspec/changes/refactor-info-filter-hub/proposal.md) · [design.md](../../openspec/changes/refactor-info-filter-hub/design.md) · [spec.md](../../openspec/changes/refactor-info-filter-hub/specs/info-filter-hub/spec.md) · [tasks.md](../../openspec/changes/refactor-info-filter-hub/tasks.md)。

## 兼容与数据影响

- **标注文件格式**：无影响，不读写或改动标注 JSON 字段。
- **配置持久化**：使用独立命名空间 `info_filter_hub/*`（存量 5 类键沿用机制 + 新增 `outer_splitter` 与 `active_tab`），静默忽略旧 `companion_bar/*` 键。
- **性能与防抖**：常规 `0 ms` 事件循环合并，单图 `>500` 对象时切换 `50 ms` 防抖合并。
- **受影响既有测试**：`tests/test_widgets/test_companion_bar.py`、`tests/test_widgets/test_custom_feature_icons_and_toolbar.py`、`tests/test_labeling/test_selection_category_stats_integration.py`、`tests/test_labeling/test_shape_filter.py`。

## 验证

- **当前验证结果（方案阶段）**：
  - `openspec validate refactor-info-filter-hub --strict` 通过（`Change 'refactor-info-filter-hub' is valid`，任务清单 `0/18`）。
  - 尚未修改业务代码，未运行产品 pytest、`black` 或 `flake8`。
- **实施阶段验收计划**：见 [tasks.md 第 4、5 节](../../openspec/changes/refactor-info-filter-hub/tasks.md) 与总体蓝图第 6 节（含专项单测、受影响目录基线对照回归、500 对象 `< 16 ms` 刷新指标及真实双屏/宽窄拖拽人工验收）。

## 迁移与回退

- 计划按“纯数据与筛选底座 → Hub 界面/主窗口接入/资源重编/集成测试 → 规格交叉标注与台账”最小可运行批次提交；实施后可通过对本分支功能提交执行 `git revert` 独立回退。

## 后续修订

| 日期 | 原因 | 实际改动 / 提交 | 验证结果 |
| --- | --- | --- | --- |
| 2026-12-03 | 完成 5 轮需求锁稿与设计评审闭环后，建立批次 1 工作分支并落盘 OpenSpec 方案（未实施代码） | 新建分支 `codex/4.2.1/refactor-info-filter-hub`，落盘总体蓝图与 `openspec/changes/refactor-info-filter-hub/`、本记录及台账 | `openspec validate refactor-info-filter-hub --strict` 通过；未实施业务代码 |
