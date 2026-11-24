# Inspector 第四批验证记录

验证日期为 2026-11-24（Asia/Shanghai）。使用 Windows、conda `x-anylabeling-cu12`、Python 3.12 和 PyQt6 offscreen。起点为 `9d9e57c7`，合入目标为 `codex/4.2.1-baseline-organization`。

## 测试

- 先新增 24 个第四批用例。实现前，空标注数量下限用例失败，规则仍返回未实现。
- 实现后 151 个 Inspector 用例、5 个标注 JSON 读写用例和 4 个子测试通过。覆盖整图零数量、分组号 `0`、非法分组与上下限、包含临界值、同组角点缺失与重复、遮挡例外、缓存失效及输入不变。
- 9,395 份合成标注首次扫描 11.901 秒，缓存复扫 1.545 秒，Qt 主线程最大心跳间隔 87.6 毫秒。
- 新增源码通过 Black，Inspector 源码和测试通过 Flake8。本轮未跑全量回归、工具栏布局、点云、真实数据集或 Inspector 窗口。

## 旧版对照

三套实现读取同一组 14 个合成标注。对照后复核了全部源文件的 SHA-256。[输入与原始对照结果](legacy-comparison.json)

- beta.4 使用本机定制副本的 `scripts/clean_book_duplicates.py`，执行只读的 `process_bytes`。该脚本在本机副本中未纳入 Git，已记录实际源码的 SHA-256。实际目标常量为 `Pen`，默认包含阈值为 `0.98`。输出中的移除索引表示旧脚本会生成的清理结果。
- 4.2.1 使用独立检出的 `20cba258`。先通过旧版 `shape_snapshots_from_raw` 读取同一标注，再执行 `run_count_constraint` 和 `run_corner_completeness`。数量行转换为旧版类别字典，角点列表转换为旧版四个位置键。该版本没有独立 Pen 包含规则，beta.4 Pen 脚本也没有数量与角点入口。

| 样本 | 旧版结果 | 当前结果 | 差异归类 |
| --- | --- | --- | --- |
| `count_empty_image` | 4.2.1 报 Pen 数量低于下限 | 整图 0 个，黄色命中 | 一致 |
| `count_group_zero` | 4.2.1 只报分组 0 缺 Pen | 同样只报分组 0，布尔与字符串组号未计入 | 一致 |
| `count_no_groups` | 4.2.1 标为已完成，问题数为 0 | 按组约束不适用，说明无合法分组 | 口径冲突 |
| `count_red_policy` | 4.2.1 固定为 warning | `warn_only=false` 标红 | 有意变更 |
| `count_invalid_scope` | 4.2.1 将未知范围按分组执行 | 返回异常并指出配置行 | 实现缺陷 |
| `pen_nested` | beta.4 会以小框为参考移除大框 | 黄色命中，保留双方引用 | 有意变更 |
| `pen_chain` | beta.4 以留下的小框为参考，得到两项移除 | 三对互相包含的矩形均保留核对证据 | 有意变更 |
| `pen_project_category` | beta.4 固定为 Pen，未处理 Tablet | 按显式配置报告 Tablet 框对 | 有意变更 |
| `pen_insufficient_boxes` | beta.4 输出保持原样 | 说明不足两个有效矩形，规则不适用 | 口径冲突 |
| `corner_duplicate_and_missing` | 4.2.1 报同组缺 br、重复 tl | 同样分别报缺失与重复，保留组内证据 | 一致 |
| `corner_explicit_occlusion` | 4.2.1 生成一条 info 问题 | 规则通过，遮挡依据记入覆盖说明 | 有意变更 |
| `corner_string_false` | 4.2.1 把非空字符串 `"false"` 当成例外 | 缺失角点仍报命中 | 实现缺陷 |
| `corner_missing_owner` | 4.2.1 在角点齐全时标为已完成 | 已配置主体类别且组内无主体，报命中 | 口径冲突 |
| `corner_missing_configuration` | 4.2.1 标为不适用 | 标为未执行，说明缺少角点类别配置 | 口径冲突 |
