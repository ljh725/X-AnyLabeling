## ADDED Requirements

### Requirement: Selected edge priority over overlapping rectangles

开启矩形边编辑并唯一选中一个可编辑矩形时，系统 SHALL 在普通对象命中排序之前处理该矩形的有效边及小框中点把手。有效性 SHALL 沿用现有角点和感应范围规则。左键按下捕获后，拖动目标 SHALL 保持为该边，直至释放或取消。

#### Scenario: 重叠框覆盖选中框的有效边

- **WHEN** 鼠标悬停并以无修饰键的左键按下选中矩形的有效边或中点把手，同时该位置命中其他矩形
- **THEN** 系统 SHALL 高亮并捕获已选中矩形的边，拖动只修改该边并保持矩形选中；释放后产生一次可撤销的编辑

#### Scenario: 未命中选中框的有效边

- **WHEN** 指针未命中有效边，功能已关闭，或当前没有唯一选中的可编辑矩形
- **THEN** 系统 SHALL 交由普通画布处理，重叠矩形仍按已有对象排序选择
