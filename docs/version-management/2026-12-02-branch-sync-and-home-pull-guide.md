# 方案 A 跨端同步与家里拉取排障指南（2026-12-02）

> 更新日期：2026-12-02（北京时间）  
> 远端仓库：`https://github.com/ljh725/X-AnyLabeling.git`  
> 上位规范：[GitHub操作说明.md](../../GitHub操作说明.md)

---

## 适用场景：什么是方案 A？

**方案 A** 指：**只推送当前功能分支到 GitHub，暂不合入集成分支 `codex/4.2.1-baseline-organization` 或版本入口 `versions/4.2.1`。**

- **优点**：集成分支保持原有稳态节点（`1cb02b4a`）不受影响；在家体验或继续修改时如发现问题，随时可切回集成分支。
- **注意点**：因为改动在**功能分支**上，家里电脑如果是**单分支克隆**（默认只跟踪 `codex/4.2.1-baseline-organization`），直接执行 `git pull` **看不到**功能分支的新代码，必须按本文第二节先显式拉取并切换到目标功能分支。

---

## 本次同步快照（2026-12-02 下午）

- **目标功能分支**：`codex/4.2.1/selection-category-stats`
- **包含的功能范围**（相对集成分支 `1cb02b4a` 的全部连续提交）：
  - 12-01 下午：双屏独立工具栏、多目标视觉降噪与跨图多标签筛选、四角括号框与悬停聚光灯（至 `3ca9fd04`）
  - 12-02 上午：重叠矩形悬停选中稳定化（`a04aea95` ~ `03401c50`）、矩形框中心点类别图标显示与图例（`65270b09` ~ `944fd1a7`）
  - 12-02 下午：Alt 自由手绘多选矩形（`31a0cd7a` ~ `1b68b221`）、选中对象类别统计、Alt 预览线加粗描边、自扩展功能图标与顶部工具栏快捷按钮（`7a81eba3` ~ `6dda128b`）
  - 本文档与操作记录提交（紧随 `6dda128b` 之后）
- **集成分支状态**：`codex/4.2.1-baseline-organization` 保持 `1cb02b4a` 不变；`versions/4.2.1` 与 `main` 不变。
- **刻意留在公司未同步的本地文件**：工作区未提交的 `.gitignore`、`AGENTS.md` 及其他临时笔记/审计报告不随本次功能代码一起推送。

---

## 一、公司端收尾推送标准步骤（方案 A）

以后每次在公司收尾、想带回家继续用时，按下面 4 步执行：

```bash
# 1. 核对当前分支与未提交改动，确认功能代码均已 commit
git status -sb
git log -n 3 --oneline

# 2. 推送当前功能分支到 GitHub（首次加 -u 建立远程跟踪）
git push -u origin <当前功能分支名>

# 3. 核对 GitHub 远端实际提交号，必须与本地 HEAD 一致
git rev-parse HEAD
git ls-remote origin refs/heads/<当前功能分支名>
```

> 推送成功后，记下**分支名**和**短提交号**（例如 `codex/4.2.1/selection-category-stats`），回家核对时以这两个信息为准。

---

## 二、家里端拉取标准步骤

### 情况 1：首次拉取这条新功能分支（家里为单分支克隆）

在家里仓库目录（如 `E:/X-AnyLabeling-4.2.1`）依次执行：

```bash
# 1. 显式拉取目标功能分支到本地远程跟踪引用
git fetch origin codex/4.2.1/selection-category-stats:refs/remotes/origin/codex/4.2.1/selection-category-stats

# 2. 切换到该分支并自动绑定跟踪关系
git checkout -t origin/codex/4.2.1/selection-category-stats

# 3. 验收：确认分支名与最新提交号与公司端一致
git branch --show-current
git log -n 3 --oneline
```

### 情况 2：已经切到该功能分支，后续日常拉取更新

```bash
git pull
```

### 可选：一次性解除家里的“单分支克隆”限制

如果以后经常在家里切换不同功能分支，可以在家里执行一次下面两条命令，把单分支跟踪改成跟踪远端全部分支：

```bash
git config remote.origin.fetch "+refs/heads/*:refs/remotes/origin/*"
git fetch origin
```

改完之后，以后公司再推任何新功能分支，回家只需 `git fetch origin` + `git checkout <新分支名>` 即可。

---

## 三、家里拉取出问题时的对应排查与解决方法

### 问题 1：`git pull` 显示 `Already up to date.`，但看不到今天的新代码

- **原因**：当前停在集成分支 `codex/4.2.1-baseline-organization`（或其他旧分支），或者家里是单分支克隆，拉不到新功能分支。
- **解决**：
  1. 先查当前分支：`git branch --show-current`。
  2. 如果不是 `codex/4.2.1/selection-category-stats`，直接按上面**第二节（情况 1）**的两条命令 `fetch` + `checkout` 切过去。

### 问题 2：报错 `fatal: couldn't find remote ref ...`（找不到远程分支）

- **原因**：分支名拼写有误，或公司端实际推送失败/推到了另一条分支。
- **解决**：
  ```bash
  git ls-remote --heads origin
  ```
  从返回的远端完整分支清单里核对准确的分支名和最新 commit hash，再重新 `fetch`。

### 问题 3：切换分支或 `git pull` 报错 `Your local changes to the following files would be overwritten`

- **原因**：家里工作区有尚未提交的本地修改，Git 为防止覆盖而中止操作。
- **解决**：
  ```bash
  # 先看改了哪些文件
  git status -sb

  # 如果家里改动需要保留：先暂存，再拉取/切换，最后恢复
  git stash push -u -m "home-wip-$(date +%Y%m%d)"
  git pull
  git stash pop
  ```
  *(如果家里改动确定是无用临时文件，先确认无重要数据后再手动删除或 `git checkout -- <文件>`。)*

### 问题 4：家里改完代码想推回公司，遇到 `rejected (non-fast-forward)`

- **原因**：GitHub 远端该分支已有更新提交（例如公司端又推了新记录）。
- **解决**：
  ```bash
  git pull --rebase origin codex/4.2.1/selection-category-stats
  # 如有冲突，按提示解决后执行 git add <文件> && git rebase --continue
  git push
  ```

### 问题 5：遇到网络波动、代理异常或 `HTTP/2` / `TLS` 报错

- **原因**：本机代理未开/失效，或网络环境对 HTTP/2 兼容性不好。
- **解决**：
  1. 先确认本机网络与 Git 代理设置（`git config --show-origin --get-regexp http\..*proxy`）。
  2. 尝试用单次命令强制 HTTP/1.1（保持 TLS 证书校验开启）：
     ```bash
     git -c http.version=HTTP/1.1 fetch origin codex/4.2.1/selection-category-stats:refs/remotes/origin/codex/4.2.1/selection-category-stats
     ```

### 问题 6：怀疑拉取不完整或不确定是不是最新代码

- **核对命令**：
  ```bash
  git branch --show-current
  git rev-parse --short HEAD
  git ls-remote origin refs/heads/codex/4.2.1/selection-category-stats
  ```
- 只要 `git rev-parse --short HEAD` 与 `git ls-remote` 返回的 commit hash 前缀完全一致，且 `git status -sb` 干净，就说明家里代码已经 100% 与 GitHub 同步。

---

## 四、后续如何升级到方案 B（合入集成分支）

当你在家和公司都确认这一批功能验收通过、不再需要回退时：
1. 在 GitHub 上发起 PR，或本地切到 `codex/4.2.1-baseline-organization` 合入 `codex/4.2.1/selection-category-stats`。
2. 推送 `codex/4.2.1-baseline-organization` 并核对远端 commit hash。
3. 在 [操作记录.md](操作记录.md) 登记合入记录。
