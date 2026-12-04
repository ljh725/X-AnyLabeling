# Specification: rectangle-edge-adjustment

## ADDED Requirements

### Requirement: Selection-aware hit priority and unselected rectangle edge tier
系统 SHALL 在画布对象命中排序中区分已选中与未选中对象：未选中框的顶点 SHALL NOT 抢占 Tier 0 最高优先级；未选中可交互矩形 SHALL 支持 Tier 1 矩形边命中（按到边距离、面积与绘制顺序排序），并沿用小目标自适应向内收缩带宽规则，确保小目标中心至少保留一半内部命中区。

#### Scenario: 未选中嵌套外框靠边命中优先于内部小框
- **WHEN** 一个较大的未选中矩形包含或重叠一个较小的未选中矩形，且光标位于外框边缘的有效感应带宽内、同时处于内框内部
- **THEN** 系统 SHALL 通过 Tier 1 矩形边命中将外框排在内部小框之前，不再因面积更大而被内部小框压制

#### Scenario: 未选中矩形角点不吞没小目标中心区
- **WHEN** 光标位于一个未选中矩形（或邻近小目标）的中心区域内，且与某未选中角点距离在常规 `epsilon` 范围内
- **THEN** 未选中角点 SHALL NOT 以 Tier 0 顶点权重抢占焦点，小目标中心区保持可正常悬停与单击选中

#### Scenario: 已选中唯一矩形仍保持最高拖边优先级
- **WHEN** 存在唯一已选中且未锁定的矩形且光标命中其有效边或中点把手
- **THEN** 系统 SHALL 继续优先处理该已选中矩形的边编辑，保持既有 `CUSTOM-130` 行为不变

### Requirement: Hover pre-selected rectangle edge and click-or-drag routing
开启矩形边编辑且未命中已选中框的有效边时，系统 SHALL 在悬停态识别未选中矩形的命中边作为临时视图状态 `(shape, edge)`（不新增底层持久化对象），实时高亮该框与对应边并切换调整光标；无修饰键左键操作 SHALL 按移动死区分流为单击选中或无缝直拖调边。

#### Scenario: 悬停重叠矩形边缘时高亮预选中边
- **WHEN** 鼠标无修饰键悬停在未选中矩形的有效边上
- **THEN** 画布 SHALL 仅以临时视图态高亮该矩形及其命中的单条边，并将光标切换为对应的水平或垂直调整箭头

#### Scenario: 预选中边上轻点直接选中矩形
- **WHEN** 用户在悬停预选中边上按下无修饰键左键，并在移动距离小于拖动死区（3~4 屏幕像素）内释放
- **THEN** 系统 SHALL 选中该矩形，不修改其顶点坐标，也不产生新的撤销记录

#### Scenario: 预选中边上按住拖动无缝进入拖边编辑
- **WHEN** 用户在未锁定的悬停预选中边上按下无修饰键左键，并拖动达到或超过拖动死区
- **THEN** 系统 SHALL 自动选中该矩形并基于原始按压点无缝接管进既有 `EdgeDrag` 拖边流程，释放后提交单次可撤销编辑

#### Scenario: 锁定矩形或带修饰键时不触发预选边直拖
- **WHEN** 预选中边所属矩形处于锁定状态，或用户按下时携带 `Ctrl` / `Shift` 修饰键
- **THEN** 系统 SHALL NOT 触发未选中边直拖，保持既有框选、单点拟合与锁定保护行为不变
