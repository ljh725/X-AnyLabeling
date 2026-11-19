# CUSTOM-130：重叠矩形的拖边优先级

- 状态：**已验证**。Windows 离屏自动化通过，真实屏幕手动操作待复核。
- 功能分类：原功能修改。
- 创建日期、最后更新日期：2026-11-19（Asia/Shanghai）。
- 基线：X-AnyLabeling 4.2.1，本地集成节点 `f456380d`。
- 工作分支：`codex/4.2.1/rectangle-edge-selection-priority`，合入目标 `codex/4.2.1-baseline-organization`。
- 依赖：[矩形边调整主规格](../../openspec/specs/rectangle-edge-adjustment/spec.md) · [本次 OpenSpec 任务](../../openspec/changes/prioritize-selected-rectangle-edge/tasks.md)。

## 问题与目标

已选中的 A 框与 B 框重叠时，A 的边即使在感应区内，也会因为普通命中把 B 排第一而失去悬停和按下。沿用旧项目的操作顺序，让当前选中框的有效边先接管鼠标，再把未命中交给普通画布。

## 修改位置与方法

- `RectangleEdgeMixin._rectangle_edge_hit()` 在自身的边或中点把手检查通过后直接返回目标。悬停和按下继续共用这一入口。
- 普通画布在边编辑未命中时继续按既有规则选择对象。拖动沿用按下位置、锁定边、裁剪和一次撤销。

## 兼容与数据影响

继续使用现有快捷键、配置、角点和感应区规则。标注数据沿用现有矩形几何及保存格式。

## 验证

- 改动前，普通边和小框中点把手被重叠框挡住的两个新增用例均在悬停环节复现失败。
- 改动后，普通边、小框把手、另一个框的角点重叠均能接管，验证了拖动目标锁定、选择保持、重叠框几何、撤销及离开边后的普通选框。
- Windows PyQt6 离屏 `pytest tests/test_canvas` 通过 770 项和 83 个子测试。OpenSpec 严格校验 25 项通过。修改源码的 Black 和 Flake8 通过。工具栏布局、点云、全仓测试及真实屏幕手动操作本轮未执行。

## 迁移与回退

用本次本地提交迁移规则、规格和测试。撤销该提交可恢复旧优先级。
