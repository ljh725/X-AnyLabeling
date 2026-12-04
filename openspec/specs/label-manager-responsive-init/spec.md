# label-manager-responsive-init Specification

## Purpose
TBD - created by archiving change label-manager-responsive-init. Update Purpose after archive.
## Requirements
### Requirement: 扫描进度反馈与界面响应
打开标签管理器扫描项目标注 JSON 期间，应用 SHALL 通过模态进度框反馈进度并保持界面事件响应，避免主窗口长时间无响应。

#### Scenario: 大量标注文件扫描期间保持响应
- **WHEN** 用户触发 `label_manager()` 且扫描耗时超过进度框显示阈值
- **THEN** 显示带进度条与取消按钮的 `QProgressDialog`，随扫描推进刷新进度并保持重绘响应

### Requirement: 支持取消扫描且不污染状态
用户在扫描阶段取消时，应用 SHALL 立即中止扫描、关闭进度框且不打开标签管理器，也不修改主窗口已有标签状态。

#### Scenario: 扫描中途点击取消
- **WHEN** 用户在 `init_label_info()` 扫描循环中触发 `progress_dialog.wasCanceled()`
- **THEN** 扫描循环立即终止，`LabelModifyDialog._scan_canceled` 为 `True`
- **AND** `parent.unique_label_list` 与 `parent.label_info` 不被本次扫描新增或改写
- **AND** `label_manager()` 直接返回，不调用 `exec()`

### Requirement: 兼容直接实例化调用
直接构造 `LabelModifyDialog(parent)` 且未取消时，对话框 SHALL 同步完成 `init_label_info()` 与 `init_ui()`，保持现有调用方与测试行为不变。

#### Scenario: 单元测试直接实例化
- **WHEN** 测试代码调用 `LabelModifyDialog(self.parent)`（如 `TestLabelManagerLocks`）
- **THEN** 构造完成后 `table_widget` 与 `parent.label_info` 已就绪，原有断言全部通过

