# rectangle-edge-adjustment Specification

## Purpose

为选中矩形提供准确且平稳的边调整操作，使贴边和近边界的小框能够编辑，同时保留内部整体移动空间，极短边通过明确的中点把手与角点区分，所有修改保持可撤销。
## Requirements
### Requirement: Nearest edge and central moving area
The system SHALL compare geometric edge distances before applying inward eligibility, SHALL NOT substitute a farther edge when the nearest is ineligible, and SHALL preserve a central moving area by limiting inward bands to at most one quarter of the perpendicular span.

#### Scenario: Pointer nearer the other edge
- **WHEN** a small rectangle spans x=0..15 and the pointer is at x=9 halfway down its long side
- **THEN** the left edge SHALL NOT capture the pointer

#### Scenario: Central press
- **WHEN** the pointer is inside the middle half of a narrow rectangle along both axes
- **THEN** edge editing SHALL leave the press available for moving the rectangle

### Requirement: Symmetric screen-space boundary access
The system SHALL expand inward access continuously as available outward space at any image boundary becomes smaller than the normal hit tolerance, using screen distances consistently across zoom levels.

#### Scenario: Near but not exactly flush
- **WHEN** a small edge is one screen pixel from the image boundary
- **THEN** a nearby inward press within the reduced band SHALL be able to capture that edge

### Requirement: Small edge midpoint handles
The system SHALL show midpoint handles on small selected rectangles while edge editing is enabled. Handle hit areas SHALL be limited by both edge length and perpendicular span so that exact vertices and the centre remain separately operable.

#### Scenario: Short edge covered by corner tolerance
- **WHEN** the user presses the visible midpoint of a short edge
- **THEN** that edge SHALL be captured even if normal corner tolerance covers the midpoint

#### Scenario: Vertex and disabled feature
- **WHEN** the user presses an exact vertex or disables edge editing
- **THEN** handles SHALL NOT intercept native vertex editing or remain displayed when disabled

### Requirement: Offset-preserving drag
The system SHALL move a captured edge by the image-space displacement from its original press, preserve the opposite edge, enforce image bounds and minimum size, and commit one undo operation.

#### Scenario: Press beside the edge
- **WHEN** left=0, the user presses at x=5 then moves to x=6
- **THEN** the left edge SHALL become 1 rather than 6

#### Scenario: Return after clamping
- **WHEN** a drag reaches a boundary then returns to its starting pointer position
- **THEN** its geometry SHALL return to the starting geometry without accumulated drift

### Requirement: Selected edge priority over overlapping rectangles

开启矩形边编辑并唯一选中一个可编辑矩形时，系统 SHALL 在普通对象命中排序之前处理该矩形的有效边及小框中点把手。有效性 SHALL 沿用现有角点和感应范围规则。左键按下捕获后，拖动目标 SHALL 保持为该边，直至释放或取消。

#### Scenario: 重叠框覆盖选中框的有效边

- **WHEN** 鼠标悬停并以无修饰键的左键按下选中矩形的有效边或中点把手，同时该位置命中其他矩形
- **THEN** 系统 SHALL 高亮并捕获已选中矩形的边，拖动只修改该边并保持矩形选中；释放后产生一次可撤销的编辑

#### Scenario: 未命中选中框的有效边

- **WHEN** 指针未命中有效边，功能已关闭，或当前没有唯一选中的可编辑矩形
- **THEN** 系统 SHALL 交由普通画布处理，重叠矩形仍按已有对象排序选择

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

