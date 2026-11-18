# CUSTOM-128 修正成本统计浮动窗口

- 状态：已验证（定向回归）。真实桌面的人工验收进度随 OpenSpec 归档保留。
- 功能分类：原功能修改。
- 日期：2026-11-18（Asia/Shanghai）。
- 工作分支：`codex/4.2.1/correction-metrics-floating-window`，起点 `48dd2729`。该起点已包含 [CUSTOM-127 Windows 启动修复](2026-11-18-fix-correction-metrics-windows-startup.md)，从集成节点 `08668196` 派生。集成目标为 `codex/4.2.1-baseline-organization`。

## 使用方式

「工作流 → 修正成本统计」打开可拖动、调大小和关闭的浮动窗口。窗口可以滚动，右侧列表的显示状态保持原样。打开窗口、点击「刷新快照」、切图或换轮时读取当前数据。采集启用后，关闭窗口仍会记录标注修正和计时，再次打开可看到最新数据。

## 实现与兼容

- [统计窗口](../../anylabeling/views/labeling/correction_metrics/panel.py)使用主窗口所属的非模态工具窗口，复用已有的四语刷新文案。
- [统计控制器](../../anylabeling/views/labeling/correction_metrics/controller.py)复用窗口，采集和计数独立于窗口显隐。[菜单入口](../../anylabeling/views/labeling/label_widget.py)负责打开统计窗口。
- 统计库结构、配置键和标注文件格式沿用现有定义。统计启用开关、完成及复核、汇总和 CSV 导出继续使用现有流程。

## 验证与回退

- Windows `x-anylabeling-cu12` 的 `tests/test_correction_metrics` 和 `tests/test_labeling/test_correction_metrics_gate.py` 共 336 项通过。覆盖右侧列表保持隐藏、窗口滚动、手动刷新、关闭后继续记录、重开看到新数据及禁用功能。
- Windows 原生 Qt 隐藏窗口复验通过，覆盖空窗口入口、模拟锁屏和解锁消息、载入第一张图片后建库及窗口关闭重开。OpenSpec 严格校验 21 项通过。
- 扩展到整个 `tests/test_labeling` 时触发外层超时。停住的数字键保存用例单独通过，另有 5 项数字键用例拆开通过。其余标注用例拆跑也达到时限，期间出现的三项失败见[维护基线记录](../../reports/maintenance_baseline_20261117/full-recheck-summary.json)。Black 和 Flake8 在修改文件中的提示与父提交一致。
- 本轮未执行全量 Windows、工具栏布局、点云、真实屏幕拖动或实际系统锁屏休眠。人工步骤见 [F4 验收清单](../../openspec/changes/archive/2026-11-18-add-annotation-correction-cost-statistics/manual-acceptance-checklist.md)。
- 可撤销本次独立功能提交恢复右侧栏面板。父提交中的 Windows 启动修复和独立保存的统计数据可保留。
