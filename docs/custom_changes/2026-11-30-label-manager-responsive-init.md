# CUSTOM-134 标签管理器扫描进度与取消

| 项目 | 记录 |
| --- | --- |
| 状态 | 已验证（自动化） |
| 功能分类 | 原功能修改 |
| 创建及更新日期 | 2026-11-30（Asia/Shanghai） |
| 原始版本与起点 | X-AnyLabeling 4.2.1，`0d4d6b6f` |
| 实现分支与提交 | `codex/4.2.1/label-manager-responsive-init` 上的 `78656bdb` |
| 工作区已有改动 | 使用当前已保存的对象 ID 批量管理分支作为起点。已有知识图谱、审计及长期任务清单改动保留在工作区。 |

## 问题与目标

从工具菜单打开标签管理器时，构造函数会读取图片列表对应的标注 JSON。文件较多时，用户需要在扫描结束前看到进度，并能停止扫描。

## 修改位置与方法

| 文件与函数 | 原行为 | 改后行为 |
| --- | --- | --- |
| `widgets/label_dialog.py` 的 `LabelModifyDialog.__init__()` 和 `init_label_info()` | 同步读取全部 JSON，再更新类别状态并初始化表格。 | 用 `WindowModal` 进度框逐图片更新进度，设置 500 ms 自动显示阈值。成功完成扫描后更新类别状态并同步初始化表格。取消时终止读取。成功、取消及异常均关闭进度框。 |
| `label_widget.py` 的 `LabelingWidget.label_manager()` | 构造完成后执行管理器对话框。 | 扫描取消时直接返回。正常打开后的确认和重载流程沿用原逻辑。 |
| `tests/test_labeling/test_label_manager_responsive_init.py` | 既有锁定测试直接构造管理器。 | 增加专项用例，覆盖完整扫描、缺失 JSON、取消、异常和空列表，并检查入口取消后跳过 `exec()`。 |

## 兼容与数据影响

- 扫描遵循现有标注输出目录规则，按图片推进进度。空图片列表仍使用已有类别初始化表格。
- 取消发生在读取阶段时，`unique_label_list` 和 `label_info` 保持原有内容。扫描仅读取标注 JSON。
- JSON 读取在 Qt 主线程中执行，进度更新处理界面事件。若单次磁盘或网络盘读取阻塞，需要等该次读取返回才能处理取消。
- 进度框复用统计总览的加载与取消文案，以及现有进度条样式。

## 验证

- 使用 Windows Conda `x-anylabeling-cu12` 的 Python 3.12 和 PyQt6 offscreen。
- 新增专项 6 项、既有锁定与分类统计接线 10 项通过。标注目录分批覆盖 343 个用例，337 项通过。6 个用例和 2 个子测试的失败均在起点 `0d4d6b6f` 复现。
- Black 对改动范围的检查通过，整文件 Black 和 Flake8 的结果与起点一致。OpenSpec 严格校验通过。[验证记录](../../reports/label_manager_responsive_init_20261130/README.md)

## 迁移与回退

迁移时应用 `78656bdb`，确认目标版本保有 `LabelModifyDialog` 与 `LabelingWidget.label_manager()` 的调用关系。回退时撤销该提交并更新本记录状态。

[OpenSpec 任务与规格](../../openspec/changes/label-manager-responsive-init/tasks.md)
