---
name: paper-repo-manage
description: 管理论文仓库列表、配置、关键词、搜索范围
metadata: {"openclaw":{"requires":{"bins":["uv"]}}}
---

# 管理论文仓库

管理已创建的论文仓库：查看列表、修改配置、管理关键词和搜索范围。

## 可用操作

### 查看仓库列表

读取 `~/.openclaw/workspace/paper-repos/repos.json`，展示所有已注册的仓库：
- slug、标题、描述、语言
- GitHub 仓库链接
- 论文数量（从 papers.jsonl 统计行数）

### 查看仓库详情

读取 `~/.openclaw/workspace/paper-repos/<slug>/config.json`，展示：
- 完整配置
- 当前关键词（keywords.md）
- 搜索范围（scope.conf）
- 论文统计

### 管理关键词

编辑 `~/.openclaw/workspace/paper-repos/<slug>/keywords.md`：
- 查看当前关键词
- 添加关键词
- 删除关键词
- 替换所有关键词

每行一个英文关键词，# 开头为注释。

### 管理搜索范围

编辑 `~/.openclaw/workspace/paper-repos/<slug>/scope.conf`：
- `openalex_filter` — OpenAlex 过滤条件
- `arxiv_categories` — arXiv 类别列表（逗号分隔）

### 管理分类

修改 `~/.openclaw/workspace/paper-repos/<slug>/config.json` 中的 `categories` 字段，
并在 `git-repo/papers/` 下创建对应目录。

### 手动触发更新

```bash
export PATH=$HOME/.local/bin:$PATH
cd {baseDir}
uv run python3 repo-auto-update.py \
  --base-dir ~/.openclaw/workspace/paper-repos \
  --repo-slug <slug> \
  --proxy http://127.0.0.1:7890
```

### 删除仓库

⚠️ 需要用户确认后才能执行：
1. 从 `repos.json` 移除条目
2. 删除 `~/.openclaw/workspace/paper-repos/<slug>/` 数据目录
3. 可选：删除 GitHub 远程仓库（`gh repo delete <slug> --yes`）
