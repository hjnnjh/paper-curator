![Paper Curator Banner](banner.png)

# Paper Curator

**Automated awesome-papers workflow powered by [OpenClaw](https://docs.openclaw.ai).**

Create and maintain GitHub paper collection repositories (like `awesome-xxx-papers`) with a single chat command. Paper Curator automatically searches for new papers, downloads PDFs, reviews relevance, generates categorized READMEs, and keeps everything in sync.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![OpenClaw](https://img.shields.io/badge/Powered%20by-OpenClaw-red)

## What It Does

```
You: "Create a paper repo about generative recommendation"
  ↓
Paper Curator:
  1. Asks you for title, categories, keywords
  2. Searches OpenAlex + arXiv for relevant papers
  3. Reviews relevance — removes off-topic papers automatically
  4. Downloads PDFs (via arXiv + Unpaywall open access)
  5. Generates a categorized README with paper tables
  6. Creates a GitHub repo and pushes everything
  7. Maintains it daily via Cron (search → review → download → update → push)
```

**Example output**: [awesome-generative-recommendation](https://github.com/hjnnjh/awesome-generative-recommendation)

## Features

- **Natural language control** — Talk to the AI agent via Telegram/Discord to create and manage repos
- **Multi-source search** — OpenAlex (250M+ papers) + arXiv (preprints)
- **Automatic relevance review** — Keyword-based filtering removes off-topic papers before download
- **PDF collection** — Downloads from arXiv and open-access sources, tracked via Git LFS
- **Smart README generation** — Categorized paper tables with PDF links, bilingual (zh/en)
- **Banner generation** — AI-generated repo banners via OpenRouter + Gemini
- **Daily auto-update** — Cron job: search → review → download → README → push
- **Local PDF import** — Bootstrap from existing paper collections with metadata extraction
- **Multi-repo management** — Manage multiple paper repos from a single registry

## Architecture

```
User (Telegram / Discord / WhatsApp)
    │
    ▼
OpenClaw Gateway (AI message gateway)
    │
    ▼
AI Agent ──► paper-repo-create   → Interactive repo creation wizard
         ──► paper-repo-manage   → Keywords, categories, config management
         ──► paper-repo-review   → Relevance review + cleanup
         ──► openclaw-image-gen  → Banner image generation
    │
    ▼
Cron Job (daily 06:00)
    └── repo-auto-update.py
        ├── repo-collect.py      → Search OpenAlex + arXiv
        ├── repo-review.py       → Auto-filter irrelevant papers
        ├── repo-download.py     → Download PDFs
        ├── repo-readme.py       → Generate/update README
        └── repo-sync.py         → Git commit + push
```

## Quick Start

### Prerequisites

- [OpenClaw](https://docs.openclaw.ai) instance
- Python 3.10+ with [uv](https://docs.astral.sh/uv/)
- `git-lfs`, `gh` CLI
- OpenRouter API key (for banner generation, optional)

### Install

```bash
git clone https://github.com/hjnnjh/paper-curator.git
cd paper-curator

# Copy scripts to OpenClaw skills directory
cp scripts/*.py scripts/pyproject.toml ~/.openclaw/skills/paper-repo-helper/

# Copy companion Skills
for skill in paper-repo-create paper-repo-manage paper-repo-review openclaw-image-gen; do
  mkdir -p ~/.openclaw/skills/$skill
  cp skills/$skill/SKILL.md ~/.openclaw/skills/$skill/
done
cp scripts/generate_image.py scripts/pyproject.toml ~/.openclaw/skills/openclaw-image-gen/

# Install Python dependencies
cd ~/.openclaw/skills/paper-repo-helper && uv sync

# Create data directory
mkdir -p ~/.openclaw/workspace/paper-repos
```

See [docs/deployment.md](docs/deployment.md) for full server deployment instructions.

### Usage via Chat

Once installed, talk to your OpenClaw agent:

#### Create a repo

```
You: Create a paper repo about graph neural networks for recommendation
```

The agent will guide you through setting up title, categories, keywords, then automatically create the GitHub repo.

#### Import existing papers

```
You: Create a GR paper repo and import PDFs from /tmp/my-papers
```

#### Review papers

```
You: Review the paper repo for off-topic papers
```

#### Manage keywords

```
You: Add keyword "contrastive learning" to the paper repo
```

#### Trigger manual update

```
You: Update the paper repo now
```

### Standalone Usage (Without OpenClaw)

The Python scripts work independently:

```bash
cd scripts

# Initialize a new repo
uv run python3 repo-init.py \
  --slug awesome-gnn-rec \
  --title "Awesome GNN for Recommendation" \
  --description "Papers on graph neural networks for recommendation systems" \
  --categories '["Survey", "Model", "Application", "Others"]' \
  --keywords "graph neural network recommendation,GNN collaborative filtering"

# Search for papers
uv run python3 repo-collect.py \
  --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec \
  --limit 30

# Review relevance (auto-remove irrelevant)
uv run python3 repo-review.py \
  --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec \
  --auto --keep-seen

# Download PDFs
uv run python3 repo-download.py \
  --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec \
  --git-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec/git-repo \
  --max-downloads 30

# Generate README
uv run python3 repo-readme.py \
  --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec \
  --git-dir ~/.openclaw/workspace/paper-repos/awesome-gnn-rec/git-repo

# Auto-update (all steps combined)
uv run python3 repo-auto-update.py \
  --base-dir ~/.openclaw/workspace/paper-repos
```

## Scripts Reference

| Script | Purpose | Key Args |
|--------|---------|----------|
| `repo-init.py` | Initialize repo data dir + Git skeleton | `--slug`, `--title`, `--categories`, `--from-local` |
| `repo-collect.py` | Search new papers → papers.jsonl | `--repo-dir`, `--limit`, `--source` |
| `repo-review.py` | Review relevance (auto/report mode) | `--repo-dir`, `--auto`, `--unreviewed-only` |
| `repo-cleanup.py` | Remove papers (metadata + PDF) | `--repo-dir`, `--ids`, `--keep-seen` |
| `repo-download.py` | Download PDFs to git-repo | `--repo-dir`, `--max-downloads`, `--proxy` |
| `repo-readme.py` | Generate README from papers.jsonl | `--repo-dir`, `--mode` |
| `repo-sync.py` | Git add + commit + push | `--git-dir`, `--message`, `--proxy` |
| `repo-auto-update.py` | Combined: collect→review→download→readme→sync | `--base-dir`, `--repo-slug` |
| `repo-extract-keywords.py` | Extract keyword suggestions from titles | `--repo-dir`, `--write-suggestions` |
| `generate_image.py` | Generate images via OpenRouter + Gemini | `--prompt`, `--output`, `--input-image` |
| `search_engines.py` | Shared OpenAlex + arXiv search module | — |
| `pdf_metadata.py` | PDF metadata extraction + filename formatting | — |

## Data Structure

```
~/.openclaw/workspace/paper-repos/
├── repos.json                          # Global repo registry
└── <slug>/
    ├── config.json                     # Repo config (title, categories, language)
    ├── papers.jsonl                    # Paper metadata (JSONL)
    ├── seen-ids.md                     # Seen IDs (dedup)
    ├── reviewed-ids.md                 # Reviewed IDs
    ├── keywords.md                     # Search keywords
    ├── scope.conf                      # Search scope config
    └── git-repo/                       # Git working directory
        ├── README.md
        ├── README_en.md
        ├── banner.png
        ├── .gitattributes              # LFS: *.pdf
        └── papers/
            ├── <Category1>/
            │   └── YYYY_Title.pdf
            └── <Category2>/
                └── YYYY_Title.pdf
```

## Auto-Update Pipeline

The daily Cron job runs a 5-step pipeline:

```
Step 1: Search    → OpenAlex + arXiv, dedup against seen-ids
Step 2: Review    → Auto-remove papers with 0 keyword matches
Step 3: Download  → arXiv PDFs + Unpaywall open access
Step 4: README    → Regenerate categorized paper tables
Step 5: Sync      → Git commit + push to GitHub
```

## Skills (OpenClaw)

| Skill | Type | Trigger |
|-------|------|---------|
| `paper-repo-create` | Interactive wizard | "Create a paper repo about X" |
| `paper-repo-manage` | Config management | "Add keyword X", "List repos" |
| `paper-repo-review` | Relevance review | "Review papers", "Clean up off-topic" |
| `paper-repo-helper` | Script collection | Used by other skills internally |
| `openclaw-image-gen` | Image generation | "Generate a banner" |

## License

MIT
