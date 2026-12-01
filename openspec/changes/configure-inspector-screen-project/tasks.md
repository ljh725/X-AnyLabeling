## 1. 屏幕样本核对

- [ ] 1.1 核对含四角点的屏幕真实标注样本，确认四角点原始标签名、`screen` / `black` / `white` 主体与角点的 `group_id` 关联方式，以及遮挡例外所用的标志位或布尔属性名。

## 2. 项目配置与测试

- [ ] 2.1 新增屏幕项目可导入 YAML 配置，填写 `label_allowlist`、`shape_type_binding`、`group_id_required` 与 `corner_completeness`（`owner_labels`、`corner_labels`、`exceptions` 等）。
- [ ] 2.2 补充项目配置导入导出、四角点完整/缺失/重复及遮挡例外的自动化测试。

## 3. 样本验证与记录

- [ ] 3.1 使用真实屏幕样本完成试跑或只读扫描核对，将配置、测试与验证记录补齐后更新相关台账并归档本变更。
