# Inspector 第二批验证记录

验证日期为 2026-11-24（Asia/Shanghai）。使用 Windows、conda `x-anylabeling-cu12`、Python 3.12 和 PyQt6 offscreen。起点为 `e41628a6`，合入目标为 `codex/4.2.1-baseline-organization`。

- 先新增 42 个类别与分组规则用例。实现前的首条断言确认缺少类别名单的结果未展示配置的中文名称。
- 实现后 101 个 Inspector 用例、5 个标注 JSON 读写用例和 4 个子测试通过。覆盖缺配置与无适用数据、组号 `0`、字符串与布尔组号、同号跨图隔离、组内成员重复与缺失、全部关键点未分组，以及仅在当前图建议包含关键点的宿主矩形。
- 9,395 份合成标注首次扫描用时 7.640 秒，缓存复扫用时 1.405 秒，Qt 主线程最大心跳间隔为 70.8 毫秒。
- Inspector 源码通过 Black，源码与测试通过 Flake8，OpenSpec strict 校验通过。

本轮验证范围为 Inspector 和标注 JSON 读写。全量回归、工具栏布局、点云、真实数据集和 Inspector 窗口留待相应验收。
