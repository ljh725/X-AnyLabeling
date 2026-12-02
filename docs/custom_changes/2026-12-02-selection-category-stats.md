# CUSTOM-139 选中对象类别统计

| 项目 | 记录 |
| --- | --- |
| 状态 | 已验证（离屏自动化 + 人工核实 + Code Review） |
| 功能分类 | 新增本地能力 |
| 创建及更新日期 | 2026-12-02（Asia/Shanghai） |
| 工作分支 | `codex/4.2.1/selection-category-stats` |
| 起点 | `1b68b2213229a6675ea9d6e65089f4ed2bd16c11`，来自 `codex/4.2.1/alt-freehand-selection` |
| 集成目标 | `codex/4.2.1-baseline-organization`，开工时为 `1cb02b4a` |
| 前置依赖 | Companion Bar（CUSTOM-135）及画布与对象列表的选区同步，包括 Alt 自由手绘多选（CUSTOM-138） |
| 实现提交 | `7a81eba3`（`feat(labeling): 新增选中对象类别统计`） |

## 问题与目标

在画布或对象列表选中标注对象时，主窗口状态栏和分离后的 Companion Bar 即时显示选中总数及类别分布。摘要按大小写不敏感字母序显示前六类，超过六类时注明类别总数。悬停提示列出全部类别及计数。空选或切图时隐藏统计。

## 修改位置与方法

| 位置 | 实施内容 |
| --- | --- |
| `selection_category_stats.py` | 按标签汇总，空值和纯空白归入未命名类别。同大小写折叠值以原字符顺序排序。 |
| `LabelingWidget` 与 `CompanionBarWindow` | 永久状态区共享摘要和悬停提示。选区、改类与对象编辑路径更新统计。分离窗口打开时同步已有选区。 |
| `LabelingWidget` 撤销、重做与切图 | 恢复后已选对象类别有变化时，按 `xanylabeling_shape_id` 重选仍可见的对象。切图在清空列表前通过画布入口取消选区。 |
| Qt 翻译资源 | 补充简体中文文案并用 `scripts/compile_languages.py` 重新生成资源。 |

## 兼容与数据影响

统计只读取当前选区。摘要和提示的刷新没有持久化字段、标注数据写入、脏状态或历史记录。撤销和重做仍使用现有形状快照。

## 验证

- 在 Windows Conda `x-anylabeling-cu12` 使用 Qt offscreen，13 项专项通过。覆盖格式化、双端同步、单选编辑、批量及数字键改类、撤销重做、实际切图、复制粘贴合并删除、简体中文资源和长标签宽度。
- `tests/test_canvas` 通过 848 项和 83 个子用例。`tests/test_labeling` 分批通过 351 项，9 个测试及 2 个子用例失败在起点复现，涉及测试替身、属性导入、Windows 路径和视频临时文件。`tests/test_widgets` 通过 71 项和 2 个子用例，画布调整的 2 个测试失败也在起点复现。
- 改动源码的 `black --check` 通过。`flake8` 的 6 条诊断均在起点复现。`openspec validate add-selection-category-stats --strict` 通过。对比了重编前后的 723 个 Qt 资源，发生内容变化的资源为 `zh_CN.qm`。
- 2026-12-02 人工核实确认通过，Code Review 通过（复验定向 13 passed、`black --check` 与 `flake8` 通过）。评审记录中的 1 项低优先级观察见 [review-notes-20261202.md](../../openspec/changes/add-selection-category-stats/review-notes-20261202.md)。
- 未覆盖范围：全量测试、CI 排除的工具栏布局和点云用例，未验证实体双屏。回归日志位于本机 `.tmp/selection-category-stats-verification/`。

## 迁移与回退

移植时同时带入统计辅助函数、两个窗口的状态栏接入、选区与历史刷新入口、翻译资源及专项测试。本批提交可独立用 `git revert` 回退。[OpenSpec 任务清单](../../openspec/changes/add-selection-category-stats/tasks.md)
