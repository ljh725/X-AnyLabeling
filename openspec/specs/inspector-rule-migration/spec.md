# inspector-rule-migration Specification

## Purpose
让 beta.4 与 4.2.1 退役前的 52 条历史检查明细逐条可回溯到新规则，明确登记并入、拆分和移出原因，并通过校验确保全部引用真实有效。
## Requirements
### Requirement: 历史明细逐条登记去处

系统 SHALL 为每条历史明细登记唯一去处，形式为 `supersedes`（并入）、`split_sources`（拆分，含每一部分的目标规则）或 `excluded`（移出，含原因）。历史明细 SHALL NOT 出现无处去或同一部分对应多条规则的情况。

#### Scenario: 查询并入的条目

- **WHEN** 按旧编号 `group_id_keypoint_integrity` 查询
- **THEN** 得到目标规则 `group_orphan`

#### Scenario: 查询拆分的条目

- **WHEN** 按旧编号 `pose_groups` 查询
- **THEN** 得到四个目标：`group_id_required`、`group_id_valid`、`group_member_unique`、`group_orphan`
- **AND** 每一部分都有对应说明

#### Scenario: 全部明细都有去处

- **WHEN** 对迁移表执行校验
- **THEN** 52 条历史明细的每一条都能在并入、拆分或移出中找到且只找到一次

### Requirement: 移出条目保留原因

系统 SHALL 记录移出范围的历史条目及其原因。规则清单 SHALL NOT 包含移出条目，但它们 SHALL 能在迁移表中查到。

#### Scenario: 查询已移出的条目

- **WHEN** 查询 `L2-09` 已标关键点越出人体框
- **THEN** 迁移表给出 `move_out` 与原因「属于人体专项」
- **AND** 规则执行时不出现该检查

### Requirement: 引用可校验

系统 SHALL 提供校验，确认所有 `supersedes` 与拆分目标都指向存在的规则编号，所有预设引用的规则都存在。

#### Scenario: 引用不存在的规则

- **WHEN** 迁移表或预设引用了声明中不存在的规则编号
- **THEN** 校验失败并列出全部悬空引用

