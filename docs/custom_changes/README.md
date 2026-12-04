# 原始功能修改与迁移记录

此目录单独保存本项目对原始功能的定制记录，供升级、代码迁移和回退参考。它与上游 `CHANGELOG.md` 分开维护。

## 记录约定

- 每项功能一个稳定编号、一份记录；后续修复追加到同一记录，明显独立的变更另建记录。
- 状态明确区分：方案、实施中、已实现待验证、已验证、已回退。方案不得作为已完成修改使用。
- 实施时记录基线提交、实际文件和函数、行为差异、依赖、数据格式影响、验证命令和结果、回退步骤。
- 迁移优先依据函数职责和行为定位；行号仅作辅助。提交后补充提交号或 PR，跨多个提交时逐项列明。
- 不将整个工作区的混合差异作为单项补丁；只归集该功能相关改动。已有未提交改动需要明确依赖和边界。
- 测试未运行、部分通过、失败均如实记录；性能目标与实测结果分开。
- 使用 [记录模板](TEMPLATE.md) 新建记录。后续本定制工作的实现、修复和迁移应同步更新记录及索引。

## 索引

当前总览：[2026-11-06 项目改动核对](2026-11-06-project-change-audit.md) · [当前相对上游的逐文件清单](inventory/source-files-20261106.tsv)。

历史入口：[截至2026-10-30的功能分类台账](CATALOG-20261030.md) · [实施前备份与恢复](BACKUP-20261030.md) · [历史逐文件清单](inventory/source-files.json)。历史功能按“原功能增强/新增能力”归类，文件是否新增另行记录。历史记录中“未提交”等表述有其当时含义，当前保存状态以最新核对及 Git 为准。

| 编号 | 功能 | 状态 | 记录 |
| --- | --- | --- | --- |
| CUSTOM-146 | 信息与筛选中心顶部紧凑两行布局调整 | 已验证并归档，6/6，41 项专项通过，待真实窗口视觉确认 | [实现记录](2026-12-04-compact-hub-header-layout.md) · [OpenSpec 归档提案](../../openspec/changes/archive/2026-12-04-compact-hub-header-layout/proposal.md) · [归档任务](../../openspec/changes/archive/2026-12-04-compact-hub-header-layout/tasks.md) |
| CUSTOM-145 | 数据集统计总览精准跳转选中、批量定位与单图增量刷新 | 已验证并归档，14/14，24 项专项通过，受影响目录零新增失败 | [实现记录](2026-12-03-add-overview-jump-and-selection.md) · [归档任务](../../openspec/changes/archive/2026-12-04-add-overview-jump-and-selection/tasks.md) · [验证记录](../../reports/overview_jump_selection_20261203/REPORT.md) |
| CUSTOM-144 | 数据集统计总览三视角重构、后台可取消扫描与多维异常筛选 | 已验证并归档，17/17，目录回归零新增失败，万图十万对象性能达标 | [实现记录](2026-12-03-upgrade-overview-multiview-filter.md) · [归档任务](../../openspec/changes/archive/2026-12-04-upgrade-overview-multiview-filter/tasks.md) · [验证记录](../../reports/overview_multiview_20261203/REPORT.md) |
| CUSTOM-143 | 信息与筛选中心（Info & Filter Hub）升级（更名、单图统计直筛、选区统计内移与宽窄自适应布局） | 已实现待验证，60 项专项通过，受影响目录零新增失败，待双屏人工验收 | [实现记录](2026-12-03-refactor-info-filter-hub.md) · [任务清单](../../openspec/changes/refactor-info-filter-hub/tasks.md) · [验证记录](../../reports/info_filter_hub_20261203/REPORT.md) · [总体蓝图](../../openspec/2026-12-03-info-filter-hub-and-overview-design.md) |
| CUSTOM-142 | 将悬停聚光按钮移动到顶部工具栏 | 已验证并合入集成分支（专项 23/23 通过，受影响目录回归零新增失败） | [实施记录](2026-12-03-move-hover-spotlight-to-top-toolbar.md) |
| CUSTOM-141 | 四角括号框功能退役 | 已验证并归档（`3dbf74aa`，15/15，专项 165 项通过，已合入集成分支） | [实施记录](2026-12-03-retire-corner-brackets.md) · [归档任务](../../openspec/changes/archive/2026-12-04-retire-corner-brackets/tasks.md) |
| CUSTOM-140 | 自扩展功能图标补齐与顶部工具栏快捷按钮 | 已验证，离屏专项 23/23 通过，用户实测确认通过 | [实施记录](2026-12-02-custom-feature-icons-and-toolbar.md) |
| CUSTOM-139 | 选中对象类别统计 | 已验证并归档，13 项专项通过，人工核实与 Code Review 通过（`7a81eba3`） | [实施记录](2026-12-02-selection-category-stats.md) |
| CUSTOM-138 | Alt 自由手绘多选矩形 | 已验证并归档，31 项专项通过，人工实测与 Code Review 通过（`31a0cd7a`） | [实施记录](2026-12-02-alt-freehand-selection.md) |
| CUSTOM-137 | 矩形框中心点类别图标显示 | 已验证并归档，含显示管理器和类别图例，定向 30 项通过 | [实施记录](2026-12-02-rectangle-center-display.md) |
| CUSTOM-136 | 多目标视觉降噪与矩形命中预选边优化 | 已验证并归档，原变更 13/13，悬停稳定化修订 5/5 | [实施记录](2026-12-01-dense-visual-inspection.md) · [原变更归档](../../openspec/changes/archive/2026-12-04-add-dense-visual-inspection/tasks.md) · [修订归档](../../openspec/changes/archive/2026-12-04-stabilize-rectangle-hover-selection/tasks.md) |
| CUSTOM-135 | 独立工具栏窗口（双屏弹出/归还、多列布局与筛选栏） | 已验证并归档，定向 13 项通过，真实双屏人工验收通过 | [实现记录](2026-12-01-detached-companion-bar.md) · [OpenSpec 归档提案](../../openspec/changes/archive/2026-12-04-add-detached-companion-bar/proposal.md) · [归档任务](../../openspec/changes/archive/2026-12-04-add-detached-companion-bar/tasks.md) |
| CUSTOM-134 | 标签管理器扫描进度与取消 | 已验证并归档，专项通过，标注目录无新增失败 | [定制记录](2026-11-30-label-manager-responsive-init.md) |
| CUSTOM-133 | 精简标注加载时的 Shape ID 日志 | 已验证，定向 23 项通过 | [定制记录](2026-11-26-shape-id-load-log.md) |
| CUSTOM-132 | 批量补全标注对象 ID | 已验证并归档，Windows 离屏专项 35 项通过 | [定制记录](2026-11-26-shape-id-batch-manager.md) |
| CUSTOM-131 | Inspector 检查规则分组与问题处理 | 已验证，课堂真实验收、共享盘扫描性能与批次留存已验证，OpenSpec 已归档；屏幕四角点配置已拆出至 [configure-inspector-screen-project](../../openspec/changes/configure-inspector-screen-project/proposal.md) | [技术文档](2026-11-23-inspector-rule-grouping.md) · [OpenSpec 归档任务](../../openspec/changes/archive/2026-11-26-inspector-rule-templates/tasks.md) |
| CUSTOM-130 | 重叠矩形的拖边优先级 | 自动化与真实窗口实测通过，已合入本地集成分支并归档 | [定制记录](2026-11-19-rectangle-edge-selection-priority.md) · [OpenSpec 归档任务](../../openspec/changes/archive/2026-11-23-prioritize-selected-rectangle-edge/tasks.md) |
| CUSTOM-128 | 修正成本统计浮动窗口 | 定向回归和 Windows 原生启动验证通过。支持手动刷新和关窗继续记录 | [定制记录](2026-11-18-correction-metrics-floating-window.md) |
| CUSTOM-127 | Windows 空窗口打开修正成本统计崩溃 | 已修复。Windows 原生启动复验与 336 项自动化回归通过 | [定制记录](2026-11-18-fix-correction-metrics-windows-startup.md) |
| CUSTOM-126 | 退役 Inspector 和 Dense Review | 已验证并归档。Windows 全量保留既有失败 | [定制记录](2026-11-18-remove-inspector-and-dense-review.md) · [归档任务](../../openspec/changes/archive/2026-12-04-remove-inspector-and-dense-review/tasks.md) |
| CUSTOM-125 | 维护基线规格校正与 Windows 训练停止复核 | 已归档。训练停止延迟已确认，修复另立变更 | [定制记录](2026-11-18-stabilize-maintenance-baseline.md) |
| CUSTOM-124 | 维护基线整理与 agent 执行交接 | 已归档，维护整理 18/18 已实施验证；完整回归 20 失败，候选未稳定，原验收缺口保留 | [说明](2026-11-17-maintenance-baseline-plan.md) · [归档执行入口](../../openspec/changes/archive/2026-12-04-organize-maintenance-baseline/HANDOFF.md) |
| CUSTOM-001 | 统计总览、标签管理器后台扫描与进度反馈 | 方案，未实施；11-02 已完成真实共享盘诊断 | [修改方案](2026-10-29-dataset-scan-progress.md) · [实测与代码分类](../../reports/tool_scan_diagnosis_20261102/REPORT.md) |
| CUSTOM-002 | 分阶段标注加载、搜索与审核一致性 | 已有实现，历史验证见报告 | [实现归档](2026-10-30-staged-loading.md) |
| CUSTOM-003 | 大数据集拖动响应优化 | 已实施，历史回归与用户体验确认见修复记录 | [修复记录](2026-10-30-canvas-dragging.md) |
| CUSTOM-119 | 标签缩放测试截图裁剪修复 | 已验证 | [修复记录](2026-11-13-shape-label-zoom-test.md) |
| CUSTOM-121 | 密集复核工作区重设计 | 已按用户决定终止并归档；代码与失败/中止证据已保存，未完成验收不再继续 | [停止记录](2026-11-17-dense-review-stop-archive.md) · [归档决定](../../openspec/changes/archive/2026-11-17-redesign-dense-review-workspace/archive-decision-20261117.md) |
| CUSTOM-122 | 关键点三层表达与画布符号 | 已验证，用户确认真实使用通过，已归档 | [定制记录](2026-11-13-keypoint-three-layer-expression.md) · [OpenSpec 任务](../../openspec/changes/archive/2026-11-19-add-keypoint-display-presets/tasks.md) · [验收](../../openspec/changes/archive/2026-11-19-add-keypoint-display-presets/acceptance.md) |
| CUSTOM-123 | Inspector 双屏导航简化（问题队列 + F1／F2 + 保存并复查） | 已验证：代码与自动化有证据；6.3 实际双屏按用户 2026-11-17 声明通过（仓库内未附截图）；已归档 | [实施与归档记录](2026-11-17-inspector-dual-screen-archive.md) · [归档变更](../../openspec/changes/archive/2026-11-17-simplify-inspector-dual-screen-navigation/tasks.md) · [操作说明](../zh_cn/inspector.md) |
| CUSTOM-109 | Inspector 检查与复核工作流 | 11-10 按用户决定行政关闭并归档 55/55；原代码/自动化 52/55，另 3 项无新增人工证据 | [实施记录](2026-11-02-inspector-workflow.md) · [行政归档依据](../../openspec/changes/archive/2026-11-10-refactor-data-inspector-workflow/archive-decision-20261110.md) · [操作说明](../zh_cn/inspector.md) · [验证](../../openspec/changes/archive/2026-11-10-refactor-data-inspector-workflow/verification.md) |
| CUSTOM-110 | 密集标注复核工作流 | 已退役并按 61/66 封存。原验收缺口与技术证据保留 | [退役决定](../../openspec/changes/archive/2026-11-18-add-dense-annotation-review-workflow/retirement-20261118.md) · [实施记录](2026-11-02-dense-annotation-review-workflow.md) · [归档任务](../../openspec/changes/archive/2026-11-18-add-dense-annotation-review-workflow/tasks.md) |
| CUSTOM-111 | 修正成本统计 | 按用户决定 54/54 归档，已同步四份主规格。人工及性能验收进度随档案保留 | [状态记录](2026-11-03-correction-cost-statistics.md) · [任务](../../openspec/changes/archive/2026-11-18-add-annotation-correction-cost-statistics/tasks.md) · [验证](../../openspec/changes/archive/2026-11-18-add-annotation-correction-cost-statistics/verification.md) |
| CUSTOM-112～116 | v4.3.0 五项画布能力恢复（工具栏、滚轮导航、三态审核、仅填充透明度、显示参数保持） | 11-09 匹配性能与真实 DPI/双屏验收记录已完成；历史交付 bundle 本轮独立恢复 10/10 指纹一致，原路径已迁入本机归档；非新增人工验收 | [恢复记录](2026-11-04-canvas-controls-restore.md) · [最新实施结果](../../openspec/changes/archive/2026-11-17-restore-v430-canvas-controls/implementation-20261105.md) · [验证](../../openspec/changes/archive/2026-11-17-restore-v430-canvas-controls/verification.md) |
| CUSTOM-117 | Ctrl + 左键拖拽多选（部分覆盖即选中） | 已验收并提交同步 GitHub（c58e16b6）；41 项交付专项通过，历史 225 项相关回归通过；11-06 用户实测确认 | [实现、修复与交付记录](2026-11-06-marquee-selection.md) |
| CUSTOM-118 | 数字键提示条复核修复：图片生命周期禁用、显示设置同步、映射解析统一、打包翻译、刷新精简 | 已实现待验证；专项 87 项通过，受影响目录失败/挂起均已在基线 `f87fdfa8` 复现；真实屏幕人工验收未做 | [实施记录](2026-11-11-digit-key-hints.md) |
| 配置持久化修复 | 配置按字段保存、冲突处理、数字绑定/设置/显示保持同步、重启恢复 | 27/27；11-09 用户按原终端完成可见保存/重启验收，本轮配置与设置合跑通过；规格已同步归档，历史局限保留 | [任务与状态](../../openspec/changes/archive/2026-11-17-fix-user-settings-persistence/tasks.md) · [验证](../../openspec/changes/archive/2026-11-17-fix-user-settings-persistence/verification.md) |
| CUSTOM-011 | 数字键绘制矩形的类别保存与绑定清理 | 11-10 类别优先级修复已提交；11-11 补修放弃绘制时残留绑定 | [实施与复核记录](2026-11-11-digit-rectangle-label-save.md) · [OpenSpec](../../openspec/changes/archive/2026-11-17-fix-digit-rectangle-label-save/tasks.md) |
| CUSTOM-101/103-显示 | 矩形创建与单点拟合预览的共边显示修复 | 11-06 单点拟合按键刷新与小框防跳修复用户验收通过，132 项隔离 Qt 回归通过；原创建/共边完整屏幕验收另见记录 | [方案与实施记录](2026-11-02-rectangle-preview-overlap-plan.md) · [操作说明](../zh_cn/rectangle_point_fit.md) · [验证](../../openspec/changes/archive/2026-11-17-fix-rectangle-preview-overlap/verification.md) |
| CUSTOM-101 | 框内单点拟合锁角即时预览与单击确认 | 11-12 单击版已实测，固定对角修订已通过自动化验证 | [实施记录](2026-11-12-point-fit-lock-click.md) · [操作说明](../zh_cn/rectangle_point_fit.md) |
| CUSTOM-101-统一手势 | Shift 单点拟合统一：框外进框锁角、按下捕获/松开提交、无效落点保留锁角、移除 Shift+Alt 同侧角 | 11-13 已验证，独立规格 87 项全部通过，用户确认人工验收通过 | [实施记录](2026-11-12-point-fit-unify-shift.md) · [操作说明](../zh_cn/rectangle_point_fit.md) · [OpenSpec](../../openspec/changes/archive/2026-11-17-unify-shift-rectangle-point-fit/proposal.md) |
| CUSTOM-010～014、101～108 | 4.2.1上的既有增强/迁移功能 | 已含于历史混合快照，非本轮新增实施 | [完整分类台账](CATALOG-20261030.md) |

现存补充记录（各自原状态不因建索引改变）：

- [矩形交互原方案](2026-10-30-rectangle-interaction-plan.md)、[Shift 锁角对齐](2026-11-11-point-fit-shift-corner-alignment.md)、[Alt 锚点设计历史](2026-11-11-point-fit-alt-anchor-design.md)。
- [项目变更审计](2026-11-06-project-change-audit.md)为当日快照。
- [停止前修复记录](2026-11-17-dense-review-followup-fixes.md)与[重设计原方案](2026-11-13-dense-review-redesign.md)为 CUSTOM-121 历史，不重启。
- CUSTOM-118 是数字键提示条，CUSTOM-011 是矩形类别保存与绑定；互不代替验收。

## 已有相关材料

CUSTOM-110 的工作区及 `xanylabeling_dense_review` 进度历史见 [OpenSpec 验证](../../openspec/changes/archive/2026-11-18-add-dense-annotation-review-workflow/verification.md)与[实施报告](../../reports/dense_review_workflow_20261102/REPORT.md)。当前旧标注兼容范围见 [CUSTOM-126](2026-11-18-remove-inspector-and-dense-review.md)。

[矩形与十字线、拟合预览共边显示调整方案](2026-11-02-rectangle-preview-overlap-plan.md)：CUSTOM-101/103 的后续显示修复，明确创建草稿共线边避让、Shift/Shift+Alt 候选橙色虚线、原框共边局部避让及恢复验证。2026-11-02 已实施并通过自动化验证；2026-11-04 修复原框几何变化后旧候选未失效的 P2，并补充真实 Canvas 事件与像素回归，见 [验证记录](../../openspec/changes/archive/2026-11-17-fix-rectangle-preview-overlap/verification.md)；真实屏幕深浅背景人工验收仍未完成。

[2026-11-02 十字线定位、代码分类与工具卡顿诊断](../../reports/tool_scan_diagnosis_20261102/REPORT.md)：区分原始/个人 beta.4 和当前 4.2.1 的十字线颜色来源；按上游已有文件修改、新增扩展模块、测试工程、生成翻译导出当前代码快照；对 14003 张真实共享盘图片对应标注完成只读分段测量。该次未改运行源码，未实施 CUSTOM-001。

[分阶段标注加载报告](../../reports/staged_annotation_loading/REPORT.md)记录了此前目录加载工作的实现、测量及复核；对应 [OpenSpec 变更](../../openspec/changes/archive/2026-11-17-staged-annotation-loading/proposal.md)。本次仅建立引用，没有重新核验或追认其实现状态；迁移时应一并检查该功能与工具扫描的交互。
