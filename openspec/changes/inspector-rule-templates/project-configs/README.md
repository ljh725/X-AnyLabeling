# Inspector 项目配置

在 Inspector 选择对应项目的标注根目录，打开「规则配置」，导入 YAML，核对后点「保存」。每份文件按该项目的标注口径填写，未列出的参数读取内置声明默认值。

| 配置 | 适用范围 |
| --- | --- |
| [A0 part1 已分组数据](a0-part1-grouped.yaml) | `sort_jsons_35100`。`person`、`head`、`face` 为矩形，17 类人体关键点为 `point`，全部要求分组号。关键点在组内至多一个，三类矩形分别按组检查上限 1。关键点以同组 `person` 为主体。允许缺失被遮挡的部位。 |
| [Pen 包含检查](pen-containment.yaml) | 使用精确类别名 `Pen` 的项目。配置保留内置包含阈值，类别名单按该项目的标注协议填写。 |

课堂动作项目的实际类别和互斥对需结合其标注协议核对。屏幕项目需要确认主体及四个角点的实际标签名。历史规则使用 `top_left` 等键标识角的位置，项目配置填写数据中的标签原文。

## 校准样本清单

清单以 JSON 的 `samples` 数组记录每对框。每项填写 `case`、`annotation`、`image` 和 `shape_indices`。`annotation` 和 `image` 使用项目根目录下的相对路径，`shape_indices` 是原始 JSON 中从零开始的两个对象索引。看图确认后，分别归入顶边对齐向下延伸、异类近同坐标或正常遮挡。

```powershell
$manifest = '校准样本.json'
$dataset = 'D:/项目根目录'
python -m anylabeling.services.inspection.calibration --samples $manifest --dataset-root $dataset --output 'reports/inspector-threshold-calibration.json'
```

有 `image` 字段的样本会验证原图存在，并核对其是否为标注 JSON 中 `imagePath` 所指的图片。标注与原图分目录保存、`imagePath` 以原图目录为基准时，添加相对于项目根目录的 `image_dir`，并传入 `--dataset-root`。课堂动作的项目根目录取 `0924课堂动作检测`。[真实样本清单](../samples/classroom-action-calibration.json)
