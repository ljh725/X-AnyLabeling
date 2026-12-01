# Inspector 规则配置面板验证

2026-11-25（Asia/Shanghai）。Windows，Conda `x-anylabeling-cu12` 的 Python 3.12.12 与 PyQt6 离屏环境。起点为 `0f1c90c1`。

| 检查 | 结果 |
| --- | --- |
| 测试先行 | 在源码实现前运行配置入口测试，按预期因窗口缺少 `config_button` 失败。 |
| 15 条新增测试 | 覆盖控件按键绑定、表格和阈值往返、无效 YAML、预设、按项目保存及重开、全量跳过原因、试跑取样和未保存画布。 |
| 窄屏布局 | 初次回归复现新增按钮挤宽工具栏、使 Qt 调整恢复后窗口位置。按钮移至扫描状态栏后，原窗口恢复测试通过。 |
| 相关回归 | `tests/test_inspector/`、`tests/test_canvas/test_navigation.py`、`tests/test_labeling/test_label_file_load.py` 和 `tests/test_labeling/test_label_file_save.py` 共 263 个用例和 4 个子测试通过，耗时 81.83 秒。 |
| 静态校验 | Inspector 源码 Black 检查、源码及测试 Flake8 检查、OpenSpec strict 校验通过。 |

当前图试跑识别了画布中尚未保存的改类，原 JSON 内容及全量问题列表保持不变。前 N 份标注按相对路径排序，取样测试验证只读取并检查所选文件。项目持久化测试确认另一目录仍读取默认值，切回和重开原项目可恢复参数及规则启用状态。

本轮未运行全仓测试及 CI 排除的工具栏布局和点云测试。繁忙真实项目的样本复查及多屏实机布局待后续验收。
