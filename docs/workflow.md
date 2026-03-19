# 论文仓库自动化工作流

## 整体架构

```mermaid
flowchart TB
    subgraph user["用户交互"]
        U["用户<br/>（聊天）"]
        CREATE["paper-repo-create<br/>创建向导"]
        MANAGE["paper-repo-manage<br/>仓库管理"]
    end

    subgraph init["仓库创建流程"]
        INIT["repo-init.py<br/>初始化数据+Git骨架"]
        COLLECT_INIT["repo-collect.py<br/>搜索初始论文"]
        DOWNLOAD_INIT["repo-download.py<br/>下载PDF"]
        IMG["generate_image.py<br/>生成Banner"]
        README_INIT["repo-readme.py<br/>生成README"]
        GH["gh repo create<br/>创建GitHub仓库"]
    end

    subgraph cron["定时维护（Cron）"]
        CRON["paper-repo-update<br/>⏰ 06:00"]
        AUTO["repo-auto-update.py"]
    end

    subgraph auto["自动更新流程"]
        COLLECT["repo-collect.py<br/>搜索新论文"]
        DOWNLOAD["repo-download.py<br/>下载PDF"]
        README["repo-readme.py<br/>更新README"]
        SYNC["repo-sync.py<br/>Git push"]
    end

    subgraph data["数据存储"]
        REPOS["repos.json<br/>仓库注册表"]
        CONFIG["config.json"]
        PAPERS["papers.jsonl"]
        SEEN["seen-ids.md"]
        KW["keywords.md"]
    end

    subgraph external["外部服务"]
        OA["OpenAlex API"]
        AX["arXiv API"]
        OR["OpenRouter API<br/>Gemini生图"]
        GITHUB["GitHub"]
    end

    %% 用户创建流程
    U -->|"创建论文仓库"| CREATE
    CREATE --> INIT
    INIT --> COLLECT_INIT
    COLLECT_INIT --> DOWNLOAD_INIT
    DOWNLOAD_INIT --> IMG
    IMG --> README_INIT
    README_INIT --> GH

    %% 用户管理
    U -->|"管理仓库"| MANAGE
    MANAGE --> REPOS
    MANAGE --> KW

    %% 定时更新
    CRON --> AUTO
    AUTO --> COLLECT
    COLLECT --> DOWNLOAD
    DOWNLOAD --> README
    README --> SYNC

    %% 数据流
    INIT --> CONFIG
    INIT --> REPOS
    COLLECT --> PAPERS
    COLLECT --> SEEN
    KW --> COLLECT
    SEEN -.->|去重| COLLECT

    %% 外部服务
    COLLECT --> OA
    COLLECT --> AX
    IMG --> OR
    SYNC --> GITHUB
    GH --> GITHUB

    %% 样式
    style user fill:#e3f2fd,stroke:#1565c0
    style init fill:#f3e5f5,stroke:#7b1fa2
    style cron fill:#e8f5e9,stroke:#2e7d32
    style auto fill:#fff3e0,stroke:#e65100
    style data fill:#fce4ec,stroke:#c62828
    style external fill:#e8eaf6,stroke:#283593
```

## 数据流向

```mermaid
flowchart LR
    subgraph 外部API
        OA["OpenAlex"]
        AX["arXiv"]
        UP["Unpaywall"]
    end

    subgraph 本地数据
        KW["keywords.md"]
        SEEN["seen-ids.md"]
        PAPERS["papers.jsonl"]
        CONFIG["config.json"]
    end

    subgraph Git仓库
        README["README.md"]
        PDF["papers/*.pdf"]
        BANNER["banner.png"]
    end

    subgraph 外部服务
        GH["GitHub"]
        OR["OpenRouter"]
    end

    KW -->|关键词| OA
    KW -->|关键词| AX
    SEEN -.->|过滤| OA
    SEEN -.->|过滤| AX
    OA -->|论文元数据| PAPERS
    AX -->|论文元数据| PAPERS
    PAPERS -->|生成| README
    PAPERS -->|下载| PDF
    UP -->|OA PDF链接| PDF
    OR -->|生成| BANNER
    README --> GH
    PDF --> GH
    BANNER --> GH
```

## 仓库创建流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as AI Agent
    participant S as Scripts
    participant GH as GitHub

    U->>A: "帮我创建一个 GR 论文仓库"
    A->>U: 询问：标题、分类、关键词...
    U->>A: 提供信息

    A->>S: repo-init.py --slug --title --categories
    S-->>A: 数据目录+Git骨架已创建

    A->>S: repo-collect.py --repo-dir
    S-->>A: 搜索到 N 篇论文

    A->>S: repo-download.py --repo-dir
    S-->>A: 下载 M 个 PDF

    A->>S: generate_image.py --prompt
    S-->>A: Banner 已生成

    A->>S: repo-readme.py --repo-dir
    S-->>A: README 已生成

    A->>GH: gh repo create + git push
    GH-->>A: 仓库已创建

    A->>U: 完成！仓库链接 + 统计
```

## Cron 时间线

```mermaid
gantt
    title 每日定时任务时间线（Asia/Shanghai）
    dateFormat HH:mm
    axisFormat %H:%M

    section 论文仓库
    paper-repo-update :06:00, 10min

    section 招聘
    xhs-job-collect      :07:00, 10min

    section 新闻
    AI每日新闻           :08:00, 5min
    国际形势日报          :08:05, 5min

    section 文献
    literature-collect    :08:30, 10min

    section 推送
    xhs-job-daily-push   :09:00, 5min
    xhs-job-push-verify  :09:05, 2min
    literature-daily-push :09:10, 10min
    literature-push-verify:09:15, 2min

    section 文献（晚间）
    literature-collect-pm :20:00, 10min
```
