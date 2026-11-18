# CUSTOM-127 修复 Windows 空窗口打开修正成本统计崩溃

- 状态：已验证。
- 功能分类：原功能修复。
- 日期：2026-11-18（Asia/Shanghai）。
- 起点：`08668196`。工作分支 `codex/4.2.1/fix-correction-metrics-windows-startup`，集成目标 `codex/4.2.1-baseline-organization`。

## 问题与修复

Windows 上启用修正成本统计后，在尚未载入图片时点「工作流 → 修正成本统计」，窗口会安装原生事件过滤器。过滤器将 `ctypes.wintypes.MSG` 的窗口句柄字段误写为 `hwnd`。收到普通窗口消息就会抛出 `AttributeError`。

[时钟适配器](../../anylabeling/views/labeling/correction_metrics/clock_adapter.py)改为读取 `hWnd`。空窗口可以先打开面板，载入第一张图片后才启动统计并创建统计库。锁屏、解锁、挂起和恢复仍按原状态逻辑处理。统计库、标注和配置的文件格式沿用现有定义。

## 验证与回退

- Windows Python 3.12 在修复前用真实 `wintypes.MSG` 复现同一异常。修复后覆盖普通消息、其他窗口的事件、锁屏解锁及挂起恢复的组合状态。
- Qt 离屏窗口复现空窗口操作，核对载入图片前的面板和统计目录、载入首图后的统计会话与建库。回归范围为 `tests/test_correction_metrics` 和 `tests/test_labeling/test_correction_metrics_gate.py`，336 项通过。
- 用独立配置和隐藏窗口运行 Windows 原生 Qt 后端。打开空窗口面板、投递模拟锁定和解锁消息、载入图片后建库均通过。未执行真实系统锁屏休眠、全量 Windows 测试、工具栏布局与点云套件。
- 按单项修复提交回退即可恢复改动前的代码。统计数据和已有标注单独保存。
