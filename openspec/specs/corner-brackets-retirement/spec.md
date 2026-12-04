# corner-brackets-retirement Specification

## Purpose
定义「四角括号框（Corner Brackets）」功能退役后的产品行为边界、旧配置兼容性及相邻视觉降噪能力的保留契约。
## Requirements
### Requirement: 移除四角括号框入口与渲染分支
应用 SHALL 移除「四角括号框（Corner Brackets）」的 `View` 菜单动作、独立工具栏 `Companion Bar` 快捷按钮，以及 `Shape` 与 `Canvas` 中仅绘制四个 L 形角臂的渲染分支。未选中、悬停、选中或处于视觉退隐态（Dimming）的矩形 SHALL 始终按完整四条边绘制轮廓（受矩形中心点隐藏框体等其他现行有效模式控制的情形除外）。

#### Scenario: 主窗口菜单与独立工具栏不再暴露四角括号框入口
- **WHEN** 用户启动应用并查看 `View` 菜单，或分离打开独立工具栏 `Companion Bar`
- **THEN** `View` 菜单与 `Companion Bar` 筛选栏中 SHALL NOT 存在「Corner Brackets / 四角括号框」开关
- **AND** `Hover Spotlight / 悬停聚光灯` 开关继续保留并在主窗口与独立工具栏之间保持双向同步

#### Scenario: 未选中与退隐矩形恢复完整四边轮廓绘制
- **WHEN** 画布中存在未选中矩形，或在多标签筛选退隐态 / 悬停聚光灯退隐态下渲染非焦点矩形
- **THEN** 这些矩形 SHALL 以完整四边轮廓绘制，不再出现边中段空白断边
- **AND** 矩形掩码显示（`show_masks`）与矩形边预选/拖边交互 SHALL 按标准矩形逻辑正常运行

### Requirement: 历史 QSettings 配置键静默兼容
应用 SHALL 允许携带历史 `QSettings` 键 `dense_visual_inspection/corner_brackets`（包括值为 `true`）的配置正常启动，且 MUST NOT 因该历史键报错、弹窗或重新激活四角括号渲染；同时 SHALL NOT 清除或破坏同一配置组下的其余有效设置（如 `dense_visual_inspection/hover_spotlight`）。

#### Scenario: 携带历史 `dense_visual_inspection/corner_brackets=true` 启动应用
- **WHEN** 隔离或既有 `QSettings` 中预先存在 `dense_visual_inspection/corner_brackets=true` 与 `dense_visual_inspection/hover_spotlight=true`，并启动主窗口
- **THEN** 应用正常启动且不触发配置错误弹窗
- **AND** 画布不会以四角括号模式渲染矩形，而 `hover_spotlight` 等现行有效设置仍按预期恢复

### Requirement: 清理专属图标与翻译资源
应用 SHALL 在确认无其他调用者后移除四角括号框专属的 `scan.svg` 工具栏图标注册及 `zh_CN.ts` 中的 `Corner Brackets` 词条，并通过仓库编译流程重新生成资源产物，不破坏其他菜单与工具栏图标。

#### Scenario: 资源重编后其余自定义功能图标与翻译完整有效
- **WHEN** 移除 `scan.svg` 与 `Corner Brackets` 词条并重新编译 Qt 资源与翻译文件
- **THEN** 应用启动与 `View` / `Workflow` 菜单、`Companion Bar` 其余按钮图标均非空且显示正常，无缺失资源报错

