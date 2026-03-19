![Paper Curator Banner](banner.png)

# Paper Curator

**自动化 awesome-papers 工作流，由 [OpenClaw](https://docs.openclaw.ai) 驱动。**

通过一条聊天指令创建并维护 GitHub 论文收集仓库（如 `awesome-xxx-papers`）。Paper Curator 自动搜索新论文、下载 PDF、审查相关性、生成分类 README，并保持同步更新。

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![OpenClaw](https://img.shields.io/badge/Powered%20by-OpenClaw-red)

## 它能做什么

```
你: "帮我创建一个 generative recommendation 论文仓库"
  ↓
Paper Curator:
  1. 询问标题、分类、关键词
  2. 从 OpenAlex + arXiv 搜索相关论文
  3. 审查相关性 — 自动移除跑题论文
  4. 下载 PDF（arXiv + Unpaywall 开放获取）
  5. 生成分类论文表格 README
  6. 创建 GitHub 仓库并推送
  7. 每日定时维护（搜索 → 审查 → 下载 → 更新 → 推送）
```

**示例仓库**: [awesome-generative-recommendation](https://github.com/hjnnjh/awesome-generative-recommendation)

## 特性

- **自然语言控制** — 通过 Telegram/Discord 对 AI Agent 下达指令
- **多源搜索** — OpenAlex（2.5 亿+ 论文）+ arXiv（预印本）
- **自动相关性审查** — 基于关键词过滤，在下载前移除不相关论文
- **PDF 收集** — 从 arXiv 和开放获取源下载，Git LFS 跟踪
- **智能 README** — 分类论文表格 + PDF 链接，支持中英双语
- **Banner 生成** — 通过 OpenRouter + Gemini AI 生图
- **每日自动更新** — Cron Job: 搜索 → 审查 → 下载 → README → 推送
- **本地 PDF 导入** — 从已有论文目录引导创建，自动提取元数据
- **多仓库管理** — 统一注册表管理多个论文仓库

## 快速开始

### 依赖

- [OpenClaw](https://docs.openclaw.ai) 实例
- Python 3.10+ 和 [uv](https://docs.astral.sh/uv/)
- `git-lfs`、`gh` CLI
- OpenRouter API Key（用于 Banner 生成，可选）

### 安装

```bash
git clone https://github.com/hjnnjh/paper-curator.git
cd paper-curator

# 复制脚本到 OpenClaw Skills 目录
cp scripts/*.py scripts/pyproject.toml ~/.openclaw/skills/paper-repo-helper/

# 复制配套 Skills
for skill in paper-repo-create paper-repo-manage paper-repo-review openclaw-image-gen; do
  mkdir -p ~/.openclaw/skills/$skill
  cp skills/$skill/SKILL.md ~/.openclaw/skills/$skill/
done
cp scripts/generate_image.py scripts/pyproject.toml ~/.openclaw/skills/openclaw-image-gen/

# 安装 Python 依赖
cd ~/.openclaw/skills/paper-repo-helper && uv sync

# 创建数据目录
mkdir -p ~/.openclaw/workspace/paper-repos
```

完整部署指南见 [docs/deployment.md](docs/deployment.md)。

### 聊天使用

安装完成后，对 OpenClaw Agent 说：

| 你说 | Agent 做 |
|------|----------|
| "创建一个 GNN 推荐论文仓库" | 引导创建流程 → 搜索 → 下载 → 生成 → 推送 |
| "创建仓库，导入 /tmp/papers 目录" | 从本地 PDF 导入 + 关键词提取 |
| "审查一下论文仓库里有没有跑题的" | 审查相关性 → 展示结果 → 确认后清理 |
| "给论文仓库加关键词 contrastive learning" | 编辑 keywords.md |
| "更新一下论文仓库" | 手动触发 collect→review→download→readme→push |
| "论文仓库有多少篇了" | 读取统计 |
| "生成一张仓库封面图" | AI 生成 Banner |

### 独立使用（不需要 OpenClaw）

Python 脚本可独立运行：

```bash
cd scripts

# 初始化
uv run python3 repo-init.py \
  --slug awesome-gnn-rec \
  --title "Awesome GNN for Recommendation" \
  --categories '["Survey", "Model", "Others"]' \
  --keywords "graph neural network recommendation"

# 搜索
uv run python3 repo-collect.py \
  --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec --limit 30

# 审查（自动移除不相关）
uv run python3 repo-review.py \
  --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec --auto --keep-seen

# 下载 PDF
uv run python3 repo-download.py \
  --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec \
  --git-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec/git-repo

# 生成 README
uv run python3 repo-readme.py \
  --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec \
  --git-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec/git-repo

# 一键更新（以上全部）
uv run python3 repo-auto-update.py --base-dir ~/.openclaw/workspace/paper-repos
```

## 自动更新流水线

每日 Cron Job 执行 5 步流水线：

```
Step 1: 搜索    → OpenAlex + arXiv，对比 seen-ids 去重
Step 2: 审查    → 自动移除 0 关键词匹配的论文
Step 3: 下载    → arXiv PDF + Unpaywall 开放获取
Step 4: README  → 重新生成分类论文表格
Step 5: 同步    → Git commit + push 到 GitHub
```

## 许可证

MIT
