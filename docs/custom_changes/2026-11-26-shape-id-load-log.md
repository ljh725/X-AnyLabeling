# CUSTOM-133 精简标注加载时的 Shape ID 日志

- 状态：已验证（自动化）
- 功能分类：原功能修改（本地扩展）
- 创建及更新日期：2026-11-26（Asia/Shanghai）
- 原始版本与基线提交：X-AnyLabeling 4.2.1，`1c4df482`
- 实现提交：`codex/4.2.1/shape-id-batch-manager` 上的 `fix(labeling): 精简标注加载的对象 ID 日志`

## 问题与修改

打开旧标注时，`LabelFile.load()` 会在内存中补齐 Shape ID。原警告逐个列出对象序号和新 ID，旧数据集逐张打开时会产生大量长日志。

| 加载结果 | 日志级别与内容 |
| --- | --- |
| 所有 ID 有效且唯一 | 无 ID 修复日志 |
| 只有缺失 ID | 一条 `DEBUG`，例如 `Temporarily filled missing Shape IDs in image.json (count=44). Save to persist them.` |
| 有无效或重复 ID | 一条 `WARNING`，例如 `Temporarily repaired Shape IDs in image.json (missing=40, invalid=1, duplicate=3). Save to persist them.` |

在 `anylabeling/views/labeling/label_file.py` 直接统计现有修复诊断的类型。日志字段为文件名和数量。默认日志级别为 `INFO`，纯缺失的调试日志只在开启 `DEBUG` 时可见。生成的 ID 随正常保存写入标注，加载过程仍只读取文件。

## 验证与回退

- Windows Conda `x-anylabeling-cu12`，PyQt6 offscreen。Shape ID、标注读取和保存的定向测试 23 项及 9 项子测试通过。
- 画布和对象 ID 批量管理目录 805 项及 83 项子测试通过。标注目录分批验证，331 项通过，8 项既有失败（含两个子测试）与 [CUSTOM-132 回归记录](2026-11-26-shape-id-batch-manager.md#验证) 一致。Windows 配置文件替换导致的离屏挂起用例已单独通过。
- Black 和 Flake8 通过。按 CI 范围排除 `tests/test_widgets/test_toolbar_layout.py` 和 `tests/test_pointcloud`。
- 迁移时应用该独立提交即可。回退提交可以恢复原加载日志格式。
