# CUSTOM-132 批量补全标注对象 ID

- 状态：已验证（自动化）
- 功能分类：新增本地能力
- 创建及更新日期：2026-11-26（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1，`8281f419`
- 实现提交：`codex/4.2.1/shape-id-batch-manager` 上的 `feat(labeling): 完成对象唯一 ID 批量管理`
- 前置依赖：现有 Shape 身份规则、Inspector 窗口和批次扫描服务

## 问题与目标

旧标注打开时可以临时补全 Shape ID，盘上的标注仍可能缺失 ID。用户可以在「工具 → 对象唯一 ID 管理」或 Inspector 的「补全唯一 ID」打开批处理对话框。Inspector 入口默认使用所选数据集。

| 位置 | 实现 |
| --- | --- |
| `services/shape_identity_batch.py` | 发现标注 JSON，复用 Shape ID 校验和 UUID 生成，逐文件统计修改和错误 |
| `services/json_storage.py` | 使用同目录临时文件原子替换。在替换前校验源文件状态 |
| `views/labeling/widgets/shape_id_dialog.py` | 配置目录和字段，显示后台进度、停止结果及错误，协调当前标注的保存与重新加载 |
| `label_widget.py` 和 `inspector/dialog.py` | 提供两个入口和关闭时的线程收尾 |

## 兼容与数据影响

- 默认持久化字段为 `xanylabeling_shape_id`。可配置自定义字段及是否递归，内置标注属性不能作为自定义 ID 字段。
- 缺失 ID 始终补全。空值、无效值和同文件重复 ID 可以分别选择是否修复。每个有效 ID 的首次出现保持原样。唯一性范围为单个标注文件。
- 无需修改的文件保留字节与时间戳。修改文件保留其他字段值和对象顺序。目录发现跳过符号链接和 Windows 目录联接点。
- 写入前检查其他程序是否修改了文件。检测到变化、读取或写入失败时报告相应路径。检查依赖文件元数据，没有跨进程锁。
- 用户停止后，已经更新的文件保留。当前标注被更新时通过正常加载路径刷新，撤销历史随重载重新建立。

## 验证

- Windows，Conda `x-anylabeling-cu12`，Python 3.12，PyQt6 offscreen。专项与 Shape 身份、标注读写共 58 项通过，另有 9 项子测试通过。
- 批量用例覆盖重复运行、修复选项、目录联接点、外部修改、停止、主窗口和 Inspector 入口、当前文件的保存与重载。
- 受影响目录共收集 1435 个用例。合跑达到超时上限，后续按目录和用例分批补齐覆盖。分批结果为 1428 个用例通过，7 个用例和 2 个子测试失败。失败均在 `8281f419` 复现，涉及属性编辑、Windows 路径、属性上传、视频流和画布调整提示文案。
- Inspector 的新增按钮移至状态栏后，窄窗口几何恢复和新入口均通过。一次目录合跑中，配置原子替换遇到 `WinError 5`，用例停在 offscreen 错误弹窗。分批复验覆盖了受影响用例。
- Black 和 OpenSpec 严格校验通过。Flake8 在新增文件无告警，改动文件中原有告警已与基线核对。
- 按仓库 CI 范围排除 `tests/test_widgets/test_toolbar_layout.py` 和 `tests/test_pointcloud`。测试使用离屏环境和临时标注。

## 迁移与回退

在包含上述 Inspector 和 Shape 身份规则的基线上应用功能提交。回退程序时可撤销该功能提交，已写入标注的字段仍留在原文件中。

[OpenSpec 任务与规格](../../openspec/changes/shape-id-batch-manager/tasks.md)
