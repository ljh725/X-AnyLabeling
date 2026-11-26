# Inspector 项目配置

在 Inspector 选择对应项目的标注根目录，打开「规则配置」，导入 YAML，核对后点「保存」。每份文件按该项目的标注口径填写，未列出的参数读取内置声明默认值。

| 配置 | 适用范围 |
| --- | --- |
| [A0 part1 已分组数据](a0-part1-grouped.yaml) | `sort_jsons_35100`。`person`、`head`、`face` 为矩形，17 类人体关键点为 `point`，全部要求分组号。关键点在组内至多一个，三类矩形分别按组检查上限 1。关键点以同组 `person` 为主体。允许缺失被遮挡的部位。 |
| [课堂动作 group1](classroom-action-group1.yaml) | `0924课堂动作检测/group1`。6 个动作类别均为矩形，按每名学生只标一种动作配置 15 对互斥关系。分组和数量约束关闭。正式检查显式启用项目校准后的顶边向下延伸分支。 |
| [Pen 包含检查](pen-containment.yaml) | 使用精确类别名 `Pen` 的项目。配置保留内置包含阈值，类别名单按该项目的标注协议填写。 |

课堂 `group1` 中的 `dele` 视为待清理标签，允许名单会报告它。早期标注的 `ohters` 仅用于样本对照。屏幕数据已核对到 `screen`、`black`、`white` 矩形，四角点的实际标签和实例关联已拆出至独立变更 [configure-inspector-screen-project](../../../configure-inspector-screen-project/proposal.md) 核对。历史规则中的 `top_left` 等键用来标识角的位置，配置须填写项目标签原文。[数据核对与阈值报告](../../../../../reports/inspector_classroom_calibration_20261125/README.md)

## 校准样本清单

清单以 JSON 的 `samples` 数组记录每对框。每项填写 `case`、`annotation`、`image` 和 `shape_indices`。`annotation` 和 `image` 使用项目根目录下的相对路径，`shape_indices` 是原始 JSON 中从零开始的两个对象索引。看图确认后，分别归入顶边对齐向下延伸、异类近同坐标或正常遮挡。

```powershell
$manifest = '校准样本.json'
$dataset = 'D:/项目根目录'
python -m anylabeling.services.inspection.calibration --samples $manifest --dataset-root $dataset --output 'reports/inspector-threshold-calibration.json'
```

有 `image` 字段的样本会验证原图存在，并核对其是否为标注 JSON 中 `imagePath` 所指的图片。标注与原图分目录保存、`imagePath` 以原图目录为基准时，添加相对于项目根目录的 `image_dir`，并传入 `--dataset-root`。课堂动作的项目根目录取 `0924课堂动作检测`。[真实样本清单](../samples/classroom-action-calibration.json)
