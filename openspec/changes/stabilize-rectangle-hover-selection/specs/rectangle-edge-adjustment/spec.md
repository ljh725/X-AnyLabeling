# Specification: rectangle-edge-adjustment

## ADDED Requirements

### Requirement: Body-first unselected rectangle selection without edge hijacking
未选中矩形 SHALL NOT 通过边命中（Tier 1）在 `_shape_hit_candidates` 中抢占全局对象排序，且未选中矩形角点 SHALL NOT 以 Tier 0 顶点权重抢占焦点；未选中矩形 SHALL 仅按框体内部命中（`contains_point`）参与排序（小框优先、同面积按绘制顺序），并在同量级交错重叠区保持当前悬停矩形的焦点粘性，直至光标离开当前矩形或进入严格更小的嵌套内框。

#### Scenario: 单向划过两个交错重叠矩形只触发一次焦点切换
- **WHEN** 两个同量级矩形 A 与 B 存在部分重叠，鼠标从 A 独有区经 A∩B 重叠区单向滑入 B 独有区
- **THEN** 悬停焦点 SHALL 在离开 A 之前稳定保持为 A，跨出 A 进入 B 独有区后一次性切换为 B，不得出现 `A → B → A → B` 来回高亮

#### Scenario: 从大外框滑入被包含的小内框时正常切入小内框
- **WHEN** 鼠标当前悬停在较大的未选中矩形上，继续滑入其内部严格更小的未选中矩形（面积小于当前框的 70%）
- **THEN** 悬停焦点 SHALL 正常切换为内部小矩形，滑出小矩形回到大矩形时恢复为大矩形

#### Scenario: 未选中矩形角点仍不吞没小目标中心区
- **WHEN** 光标位于未选中矩形中心区域且处于某未选中角点的常规 `epsilon` 范围内
- **THEN** 未选中角点 SHALL NOT 以 Tier 0 顶点权重抢占焦点，小目标中心区保持可正常悬停与单击选中

#### Scenario: 显式重叠轮切不受焦点粘性阻塞
- **WHEN** 悬停聚光灯开启且光标停留在重叠区域，用户触发 `Tab` 或 `Alt + 滚轮`
- **THEN** 系统 SHALL 正常在当前位置的重叠候选队列间循环切换焦点对象

### Requirement: Self-only hover pre-selected rectangle edge and click-or-drag routing
开启矩形边编辑且未命中已选中唯一矩形的有效边时，悬停预选中边 SHALL 仅针对已由框体选中机制确定的当前悬停矩形（`hits[0]`）自身判定，以临时视图态 `(shape, edge)` 高亮该边并切换调整光标；无修饰键左键操作 SHALL 按移动死区（3.5 屏幕像素）分流为单击选中或无缝进入 `EdgeDrag` 直拖，`locked` 矩形与携带 `Ctrl`/`Shift` 修饰键时不触发预选边高亮或直拖。

#### Scenario: 当前悬停矩形靠自身内侧边缘时高亮预选中边且不被邻框边抢夺
- **WHEN** 鼠标在当前悬停矩形 A 内部滑近 A 的右边（即使此前经过了相邻重叠框 B 的左边）
- **THEN** B 的左边 SHALL NOT 抢占焦点；当光标进入 A 右边的有效向内带宽时，系统高亮 A 的右边并切换水平调整光标

#### Scenario: 当前悬停矩形预选中边支持轻点选中与拖动直调
- **WHEN** 用户在当前悬停矩形的预选中边上按下无修饰键左键，移动小于 3.5 屏幕像素松开，或拖动达到 3.5 屏幕像素及以上后松开
- **THEN** 轻点 SHALL 仅选中该矩形且不产生撤销记录；拖动达到死区 SHALL 自动选中该矩形并无缝接管进既有 `EdgeDrag` 拖边流程，释放时提交单次可撤销编辑
