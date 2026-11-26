## Why

`inspector-rule-templates` 已完成 `corner_completeness` 规则实现及 `A0 part1`、`Pen`、课堂动作 `group1` 三份项目配置与实测验收。在屏幕项目样本抽查中，已核对 `screen`、`black`、`white` 矩形类别，但现有抽查批次不含四角点实例，四角点的原始标签名、遮挡例外字段及与屏幕主体的分组关联方式仍待确认（见[屏幕抽查与校准报告](../../../reports/inspector_classroom_calibration_20261125/README.md)）。

为避免未核实的屏幕项目参数阻塞 `inspector-rule-templates` 验收与归档，将屏幕项目配置拆分为独立变更跟踪。

## What Changes

- 针对含四角点的真实屏幕标注样本，确认四角点原始标签原文、遮挡例外标志/布尔属性及 `group_id` 实例关联方式。
- 新增屏幕项目可导入 YAML 配置并补充配置导入与规则执行测试，覆盖 `label_allowlist`、`shape_type_binding`、`group_id_required` 与 `corner_completeness`。
- 在屏幕真实样本上完成试跑或只读扫描核验并更新项目配置目录说明。

## Capabilities

### New Capabilities

无。`corner_completeness`、`group_id_required` 等规则及 YAML 项目配置机制已在 `inspector-rule-templates` 主规格中定义与实现。

### Modified Capabilities

无。

## Impact

- 仅新增屏幕项目 YAML 配置、对应文档与测试，不修改核心规则引擎行为（除非真实样本暴露 `corner_completeness` 口径差异）。
- 关联记录：[CUSTOM-131](../../../docs/custom_changes/2026-11-23-inspector-rule-grouping.md)。
