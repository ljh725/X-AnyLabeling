# inspector-rule-declaration Specification

## Purpose
用一份机器可读的声明描述全部检查规则，使界面、执行和文档读取同一来源，并在运行后明确区分「查过没问题」和「没有检查」。
## Requirements
### Requirement: 规则声明是唯一来源

系统 SHALL 从应用内置的 [Inspector 规则声明](../../../anylabeling/configs/inspector_rules.yaml) 或同结构的规则声明读取规则清单、执行条件、参数与严重度。配置界面的控件 SHALL 由参数声明生成，参数读取 SHALL NOT 依赖控件创建顺序。

每条规则 SHALL 声明 `id`、`title`、`scope`、`severity`、`requires_config`、`requires_source`、`requires_data` 与 `params`。`id` SHALL 全局唯一且语义稳定；历史条目通过 `supersedes` 或 `split_sources` 指向它。

#### Scenario: 参数界面由声明生成

- **WHEN** 打开规则配置面板
- **THEN** 每条规则的参数控件按 `params` 的类型、默认值与取值范围生成
- **AND** 修改参数后重新读取，取到的是该参数的值，与控件创建顺序无关

#### Scenario: 规则编号保持稳定

- **WHEN** 规则实现更新但检查语义不变
- **THEN** `id` 保持不变，历史结果仍可按同一编号回溯

### Requirement: 执行条件决定运行状态

系统 SHALL 在每次运行时为每条规则产出且只产出一个状态：通过、命中、未执行、不适用、异常。

- `requires_config` 不满足时 SHALL 记为未执行，并指明缺少的配置项
- `requires_source` 不满足时 SHALL 记为未执行，并指明缺少的数据源
- `requires_data` 不满足时 SHALL 记为不适用
- 规则抛出异常时 SHALL 记为异常
- 只有通过和命中 SHALL 计为已检查；未执行、不适用、异常 SHALL NOT 计入通过

#### Scenario: 缺少类别名单

- **WHEN** 运行 `label_allowlist` 且允许名单为空
- **THEN** 该规则状态为未执行，说明缺少类别名单
- **AND** 结果汇总的通过数量不因此增加

#### Scenario: 数据中没有关键点

- **WHEN** 运行 `group_orphan` 且本次数据没有任何 `point` 对象
- **THEN** 该规则状态为不适用
- **AND** 界面不把它显示为通过

#### Scenario: 缺少图片尺寸

- **WHEN** 标注 JSON 缺少 `imageWidth` 或 `imageHeight`
- **THEN** `image_bounds` 状态为未执行并说明缺少图片尺寸

#### Scenario: 规则实现出错

- **WHEN** 某条规则执行时抛出异常
- **THEN** 该规则状态为异常并单独提示
- **AND** 其他规则的结果不受影响

### Requirement: 预设只提供初始配置

系统 SHALL 把预设作为初始勾选与参数值使用。预设 SHALL NOT 参与运行时决定规则是否执行；是否执行只由 `requires_*` 声明与本次配置决定。

#### Scenario: 切换预设

- **WHEN** 用户从「纯矩形·多类别」切到「人体框与关键点」
- **THEN** 未在新预设中列出的规则不执行
- **AND** 其状态按执行条件记为未执行或不适用，而不是通过

### Requirement: 阶段记在运行批次

系统 SHALL 在每次运行记录批次编号与阶段（前期、后期），结果挂在批次下。规则声明 SHALL NOT 携带阶段字段。

#### Scenario: 对比两个阶段

- **WHEN** 同一数据集先运行前期，再运行后期
- **THEN** 两次结果分属两个批次，可分别查看
- **AND** 后期批次以最近一次配置相同且已完成的前期批次为基准，显示问题数差量

