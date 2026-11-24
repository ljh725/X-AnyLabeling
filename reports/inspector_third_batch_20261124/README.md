# Inspector 第三批验证记录

验证日期为 2026-11-24（Asia/Shanghai）。使用 Windows、conda `x-anylabeling-cu12`、Python 3.12 和 PyQt6 offscreen。起点为 `e974ac7c`，合入目标为 `codex/4.2.1-baseline-organization`。

## 测试

- 先新增重框与校准测试。实现前首条断言确认完全同坐标的两个矩形仍显示规则未实现。
- 实现后 127 个 Inspector 用例、5 个标注 JSON 读写用例和 4 个子测试通过。新增 26 个用例覆盖同坐标容差、互斥类别、medium 阈值和覆盖值、分支合并、合法包含、模拟遮挡、缓存失效与校准报告。
- 9,395 份合成标注每份含 12 个不同位置的矩形。首次扫描 9.238 秒，缓存复扫 1.458 秒，主线程最大心跳间隔 65.3 毫秒。
- 本轮未跑全量回归、工具栏布局或点云，也未覆盖真实样本与界面操作。新增源码通过 Black，源码和测试通过 Flake8。

## 合成样本校准

报告记录逐对矩形坐标、IoU、小框覆盖率、中心距离、面积比、宽高比、边距、顶边差、横向覆盖和向下延伸比例，以及每类样本的最小值、中位数、最大值和当前阈值切点。[合成校准报告](synthetic-calibration.json)

| 合成样本 | IoU | 小框覆盖率 | 正式重框分支 | 试跑重框分支 |
| --- | ---: | ---: | --- | --- |
| 同类顶边对齐且大框向下延伸 | 0.548 | 1.000 | 无 | 包含 |
| 互斥类别近同坐标 | 0.980 | 0.990 | 互斥同坐标 | 互斥同坐标、近重合、包含 |
| 两个学生的遮挡形态 | 0.190 | 0.320 | 无 | 无 |

该报告用于核对计算、配置与分支。等三类真实样本确认后再确定正式阈值。当前顶边对齐向下延伸分支保持关闭。

## 运行校准

从仓库根目录运行。清单中的标注路径以清单所在目录为基准，`shape_indices` 使用原始 `shapes` 列表从 0 开始的索引。每个样本指定一个框对，同一类型可列多条。可通过 `settings` 覆盖两条规则的参数，并通过 `shared_settings` 设置互斥类别对。

```json
{
  "samples": [
    {
      "case": "cross_label_near_exact",
      "annotation": "samples/frame.json",
      "shape_indices": [0, 1]
    }
  ],
  "shared_settings": {
    "mutex_pairs": [["listening", "turning the head"]]
  }
}
```

```powershell
& 'C:/Users/20441/.conda/envs/x-anylabeling-cu12/python.exe' -m anylabeling.services.inspection.calibration --samples .tmp/sample-manifest.json
```

默认输出到 `reports/inspector-threshold-calibration.json`，可用 `--output` 指定其他报告路径。
