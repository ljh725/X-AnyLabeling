# shape-id-batch-manager Specification

## Purpose
TBD - created by archiving change shape-id-batch-manager. Update Purpose after archive.
## Requirements
### Requirement: 补全目录中的对象 ID

工具 SHALL 处理指定目录中的 X-AnyLabeling 标注 JSON，按用户选择递归，并使用默认的 `xanylabeling_shape_id` 或指定的自定义字段。

#### Scenario: 保留第一个合法 ID

- **WHEN** 标注对象的 ID 缺失、无效或在同一文件重复，且相应修复选项已启用
- **THEN** 工具补全缺失项，修复所选问题，并保留每个合法 ID 的首次出现和其他字段

#### Scenario: 重复运行

- **WHEN** 文件中的目标 ID 全部有效且唯一
- **THEN** 工具报告文件无需修改并保留文件时间戳

#### Scenario: 文件失败或用户停止

- **WHEN** 检测到无效、不可访问或已被修改的文件，或者用户请求停止
- **THEN** 工具报告错误或停止状态，保留已完成的原子写入

### Requirement: 从主窗口和 Inspector 启动

应用 SHALL 提供主窗口工具菜单和 Inspector 的入口，并在从 Inspector 打开时使用选择的数据集目录。

#### Scenario: 当前标注在批处理范围内

- **WHEN** 当前标注含未保存修改，且用户启动可能修改该标注的批处理
- **THEN** 应用先走现有标注保存流程，取消时保持原数据与编辑状态

#### Scenario: 批处理更新当前标注

- **WHEN** 批处理写入当前打开的标注文件
- **THEN** 应用重新加载该标注，使画布和后续保存使用磁盘上的 ID

#### Scenario: 运行时关窗

- **WHEN** 用户在批处理期间请求关闭对话框或应用
- **THEN** 应用请求停止，并等待后台线程自然退出后再关闭

