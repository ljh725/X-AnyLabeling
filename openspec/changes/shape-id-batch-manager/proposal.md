# 批量补全标注对象 ID

## Why

旧标注在画布打开时可以临时补齐对象 ID，但目录中未保存的标注仍可能缺少持久 ID，Inspector 定位时也可能缺少稳定引用。需要一个可从主窗口或 Inspector 打开的目录批处理工具。

## What Changes

- 为 X-AnyLabeling 标注 JSON 补全缺失的对象 ID，可选择修复空值、无效值和同文件重复值。
- 默认使用 `xanylabeling_shape_id`，也可选择自定义字段和是否递归处理。
- 在后台逐文件写入，并显示进度、停止结果和失败文件。涉及当前标注时，协调未保存编辑与重新加载。

## Capabilities

### New Capabilities

- `shape-id-batch-manager`：目录级标注对象 ID 补全及当前编辑会话同步。

### Modified Capabilities

无。

## Impact

涉及主窗口工具菜单、Inspector 以及目标目录的标注 JSON。唯一性按单个标注文件校验。
