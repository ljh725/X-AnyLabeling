<div align="center">

# X-AnyLabeling · Enhanced Edition

**面向密集目标、多类别与双屏高效精修的 X-AnyLabeling 深度增强版**

[![Base Version](https://img.shields.io/badge/Base-X--AnyLabeling%20v4.2.1-2563eb.svg)](https://github.com/CVHub520/X-AnyLabeling/releases/tag/v4.2.1)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab.svg)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-PyQt6-41cd52.svg)](https://www.riverbankcomputing.com/software/pyqt/)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

[核心亮点](#-核心扩展与增强亮点) · [界面预览](#-界面预览) · [快速开始](#-快速开始) · [分支与文档](#-分支说明与文档索引) · [开源协议](#-致谢与开源协议声明)

</div>

---

## 📖 项目简介

本项目基于开源自动标注工具 [**X-AnyLabeling v4.2.1**](https://github.com/CVHub520/X-AnyLabeling) 进行持续二次开发与交互重构，在完整保留上游 AI 自动标注、多模态与跨平台能力的基础上，重点针对**高密度目标场景、大数据集加载卡顿、多类别筛选、双屏协作与精细化人工精修**进行了系统性增强。

---

## ✨ 核心扩展与增强亮点

### 1. 信息与筛选中心（Info & Filter Hub）与双屏协作
- **独立双屏工具栏窗口**：支持将右侧栏一键弹出为独立窗口拖至副屏，支持多列布局、宽窄自适应切换与重启状态记忆。
- **紧凑两行顶栏布局**：单行集成类别多选、Group ID、退隐/隐藏模式、反选、清空、列数切换与数据集总览入口，下方内嵌柔和底色摘要条带。
- **单图统计直筛与选区统计**：实时展示当前图类别计数与已选对象按类别统计（超限自动截断并提供完整 Tooltip），点击统计项即可快速直筛。

### 2. 非模态三视角数据集统计总览与精准跳转
- **后台可取消扫描**：采用内存快照与后台扫描机制，万图十万对象级数据集扫描不阻塞主界面，支持随时取消。
- **三视角与多维异常筛选**：提供按图、按类、按对象三视角视图（`QTableView + Model/Proxy`）及多维异常条件组合筛选、双击下钻与全量 CSV 导出。
- **精准跳转选中与单图刷新**：双击单行或同图多选批量跳转定位并自动选中目标对象，保留未保存保护、三级对象防误选匹配与单图增量快照刷新。

### 3. 多目标视觉降噪与密集标注体验优化
- **多标签跨图保持与视觉退隐（Dimming）**：支持多类别联合筛选且切换图片不重置；非筛选对象自动降噪退隐并支持点击穿透，避免误选误删。
- **悬停聚光灯（Hover Spotlight）**：一键开启后仅高亮当前焦点对象，其余对象自动退隐；重叠框支持滚轮/`Tab` 轮切候选。
- **矩形中心类别图标与图例**：支持在矩形框中心绘制自定义类别图标，配套独立显示管理器与当前图像图例面板。

### 4. 高效画框、选区与编辑交互
- **Alt 自由手绘多选矩形**：编辑模式下支持 `Alt + 左键` 自由绘制选区批量框选矩形，带双层高对比度预览描边。
- **Shift 单点拟合与重叠拖边优化**：统一 Shift 锁角单点拟合手势；优化重叠矩形的边命中优先级与悬停稳定粘性，避免鼠标滑动来回跳变。
- **数字键快捷改标与批量编辑**：支持数字键快捷绘制/改类与提示条，配合 `Ctrl + 左键` 部分覆盖框选大幅提升精修效率。

### 5. 对象管理、关键点与大数据集性能
- **关键点三层视觉表达**：支持面向真实标注场景的关键点分层符号与显示预设。
- **标注对象 ID 批量管理 & 标签管理器防卡顿**：支持批量补全对象唯一 ID、精简加载日志；标签管理器支持初始化扫描进度显示与取消。
- **大数据集流畅度优化**：分阶段标注加载、后台搜索回填、大数据集画布拖动防卡顿，以及设置字段级持久化与窗口参数恢复。

> 完整的逐项定制台账、技术设计与验证报告请查阅 [定制功能总索引](docs/custom_changes/README.md)。

---

## 🖼️ 界面预览

> 以下为推荐展示位，后续将真实截图放入 `assets/screenshots/` 目录并按对应文件名保存即可自动展示：

| 场景 | 预览（待补充截图） |
| --- | --- |
| **主界面 + 双屏信息与筛选中心（Info & Filter Hub）** | `assets/screenshots/hub-dual-screen.png` |
| **非模态三视角数据集统计总览与精准跳转** | `assets/screenshots/overview-multiview.png` |
| **多目标视觉降噪、悬停聚光灯与中心类别图标** | `assets/screenshots/dense-visual-inspection.png` |

---

## 🚀 快速开始

### 环境要求
- **Python 3.11+**（推荐 Python 3.12 + Conda 虚拟环境）
- **PyQt6**（依赖将随安装自动拉取）
- ⚠️ **注意**：`onnxruntime`（CPU）与 `onnxruntime-gpu`（GPU）互斥，请勿同时安装。

### 安装步骤

```bash
# 1. 克隆仓库（默认分支即为最新稳定增强版）
git clone https://github.com/ljh725/X-AnyLabeling.git
cd X-AnyLabeling

# 2. 创建并激活独立环境（推荐）
conda create -n x-anylabeling python=3.12 -y
conda activate x-anylabeling

# 3. 按需选择 CPU 或 GPU 版本安装（二选一）
pip install -e ".[cpu]"          # CPU 版本
# pip install -e ".[gpu]"        # CUDA 12.x GPU 版本
# pip install -e ".[gpu-cu11]"   # CUDA 11.x GPU 版本
# pip install -e ".[gpu-cu13]"   # CUDA 13.x GPU 版本
```

### 启动应用

```bash
python anylabeling/app.py
# 或使用安装后的命令行入口
xanylabeling
```

---

## 🌿 分支说明与文档索引

| 分支 | 定位 | 说明 |
| --- | --- | --- |
| **`main`**（默认） | 稳定发布版 | 基于 X-AnyLabeling v4.2.1 的对外可用增强版，推荐直接克隆使用 |
| **`dev`** | 日常开发主线 | 新扩展功能的日常集成与回归验证分支，稳定后定期合入 `main` |

> 历史旧版（4.0.0-beta.4）已归档至标签 [`archive/versions/4.0.0-beta.4`](https://github.com/ljh725/X-AnyLabeling/tree/archive/versions/4.0.0-beta.4)。

- 📋 [定制功能台账与验证记录](docs/custom_changes/README.md)
- 🧭 [GitHub 版本管理操作说明](GitHub操作说明.md)
- 📝 [仓库版本操作记录](docs/version-management/操作记录.md)
- 📚 [原版官方安装与模型文档（v4.2.1）](https://github.com/CVHub520/X-AnyLabeling/tree/v4.2.1)

---

## ⚖️ 致谢与开源协议声明

- **上游致谢**：本项目基于 [CVHub520/X-AnyLabeling](https://github.com/CVHub520/X-AnyLabeling)（`v4.2.1`）进行二次开发与功能扩展，衷心感谢原作者及开源社区的卓越贡献。
- **修改声明**：本仓库在原版基础上新增和修改了上述扩展功能与交互组件（`Modifications & Extensions Copyright (C) 2026 ljh725`），详细变更历史见 [docs/custom_changes/README.md](docs/custom_changes/README.md) 与 Git 提交记录。
- **开源协议**：遵循原项目的 [**GNU General Public License v3.0（GPL-3.0）**](LICENSE) 开源发布。任何人均可依据 GPL-3.0 协议自由使用、修改与再分发本软件；若公开发布基于本项目的修改版或打包程序，请同样保留 [LICENSE](LICENSE)、原作者及本项目声明，并以 GPL-3.0 协议公开对应源码。本软件按“原样（AS IS）”提供，不提供任何明示或暗示担保。
