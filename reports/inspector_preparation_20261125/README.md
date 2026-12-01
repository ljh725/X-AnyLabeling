# Inspector 项目配置及样本准备验证

2026-11-25（Asia/Shanghai），从 `ddc00377` 开始。在 Windows 上使用 Conda `x-anylabeling-cu12` 和 PyQt6 离屏运行测试。

## 项目数据

- A0 part1 的 `sort_jsons_35100` 目录含 35,100 份 JSON。按路径排序均匀抽查 300 份，共 16,462 个对象，覆盖 `person`、`head`、`face` 三个矩形类别和 17 个关键点类别。抽查对象均有合法分组号，同组内未发现同类重复。配置按组检查矩形上限与关键点唯一性，允许遮挡部位缺失。[A0 项目配置](../../openspec/changes/inspector-rule-templates/project-configs/a0-part1-grouped.yaml)
- A0 part2 原始排序目录抽查显示类别中带有实例编号，分组号为空，适用的规则配置需按该数据转换后的约定填写。屏幕四角点的历史配置保留了四个位置键，实际项目标签名待确认。
- Pen 使用历史清理脚本确认的精确类别名 `Pen`。导入及命中测试覆盖了大小写区分。[Pen 配置](../../openspec/changes/inspector-rule-templates/project-configs/pen-containment.yaml)

## 测试与进度

- 先写迁移、校准路径与可导入配置的测试。实现前监测到对应入口缺失，补齐后 11 条新增测试通过。Inspector 全目录 **196 个用例通过**，耗时 113.89 秒。Black、Flake8、OpenSpec strict 校验通过。
- 迁移校验脚本确认 52 个历史编号一一登记，覆盖 36 条并入或沿用、4 条拆分和 12 条移出。拆分和预设悬空引用会逐项报告。[脚本](../../scripts/validate_inspector_rule_migration.py)
- 校准清单支持项目根目录下的相对路径，验证声明原图和标注引用一致。真实课堂动作项目的样本与类别参数待核对。自动审批拒绝读取历史记录中的私有网络共享，理由是该数据源尚未得到用户明确授权。
- 第 1.3 项已完成。第 1.1 项已交付两个可独立验证的配置；第 1.2 项已验证工具入口。真实校准场景仍待看图。未运行全仓、工具栏布局或点云测试。
