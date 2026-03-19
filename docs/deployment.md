# Server Deployment Guide

This guide covers deploying Paper Curator on a server running [OpenClaw](https://docs.openclaw.ai).

## Prerequisites

| Dependency | Install | Purpose |
|------------|---------|---------|
| OpenClaw | [docs.openclaw.ai](https://docs.openclaw.ai) | AI gateway (runs Skills, Cron Jobs) |
| `uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` | Python package manager |
| `git-lfs` | `apt install git-lfs && git lfs install` | Track PDFs in Git |
| `gh` | [cli.github.com](https://cli.github.com) | Create GitHub repos |

## Step 1: Install Skills

```bash
# Clone this repo
git clone https://github.com/hjnnjh/paper-curator.git
cd paper-curator

# Core scripts
cp scripts/*.py scripts/pyproject.toml \
  ~/.openclaw/skills/paper-repo-helper/

# Companion Skills
cp skills/paper-repo-create/SKILL.md   ~/.openclaw/skills/paper-repo-create/SKILL.md
cp skills/paper-repo-manage/SKILL.md   ~/.openclaw/skills/paper-repo-manage/SKILL.md
cp skills/paper-repo-review/SKILL.md   ~/.openclaw/skills/paper-repo-review/SKILL.md
cp skills/openclaw-image-gen/SKILL.md  ~/.openclaw/skills/openclaw-image-gen/
cp scripts/generate_image.py scripts/pyproject.toml ~/.openclaw/skills/openclaw-image-gen/
```

## Step 2: Install Python Dependencies

```bash
cd ~/.openclaw/skills/paper-repo-helper && uv sync
cd ~/.openclaw/skills/openclaw-image-gen && uv sync
```

## Step 3: Configure Git

```bash
git config --global user.name "your-github-username"
git config --global user.email "your-email@users.noreply.github.com"
gh auth login
gh auth setup-git
```

## Step 4: Configure Environment Variables

Add `OPENROUTER_API_KEY` to your OpenClaw config (`~/.openclaw/openclaw.json`):

```json5
{
  env: {
    "OPENROUTER_API_KEY": "sk-or-v1-xxx"
  }
}
```

## Step 5: Create Data Directory

```bash
mkdir -p ~/.openclaw/workspace/paper-repos
```

## Step 6: Set Up Cron Job (Optional)

Add a daily auto-update Cron Job via `~/.openclaw/cron/jobs.json`:

```json
{
  "name": "paper-repo-update",
  "enabled": true,
  "schedule": {
    "kind": "cron",
    "expr": "0 6 * * *",
    "tz": "Asia/Shanghai"
  },
  "sessionTarget": "isolated",
  "wakeMode": "now",
  "payload": {
    "kind": "agentTurn",
    "message": "Execute the following command to auto-update all paper repos:\n\n  export PATH=$HOME/.local/bin:$PATH\n  cd ~/.openclaw/skills/paper-repo-helper\n  https_proxy=http://127.0.0.1:7890 http_proxy=http://127.0.0.1:7890 uv run python3 repo-auto-update.py --base-dir ~/.openclaw/workspace/paper-repos --proxy http://127.0.0.1:7890 2>&1\n\nOutput the script result directly.",
    "thinking": "low",
    "timeoutSeconds": 600,
    "lightContext": true
  },
  "delivery": {
    "mode": "silent",
    "channel": "discord",
    "to": "<your-channel-id>"
  }
}
```

> **Note**: Remove the `--proxy` flags if your server has direct internet access.

## Step 7: Verify

```bash
openclaw skills list --eligible | grep paper-repo
```

All 4 Skills should show `✓ ready`.

## Proxy Notes

If your server is behind a firewall (e.g., China mainland), scripts support `--proxy http://127.0.0.1:7890` for:
- OpenAlex / arXiv API access
- PDF downloads
- GitHub push
- OpenRouter API (image generation)

The Cron Job message should include `https_proxy` / `http_proxy` environment variables.
