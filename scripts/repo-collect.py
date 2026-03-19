#!/usr/bin/env python3
"""
论文搜索脚本 — 为指定仓库搜索新论文，追加到 papers.jsonl + seen-ids.md。

用法：
  uv run python3 repo-collect.py --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers --limit 20
  uv run python3 repo-collect.py --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers --source arxiv --limit 10
"""

import argparse
import json
import sys
import time
from pathlib import Path

from search_engines import (
    load_scope,
    parse_keywords,
    load_seen_ids,
    search_openalex,
    search_arxiv,
)


def main():
    parser = argparse.ArgumentParser(description="为论文仓库搜索新论文")
    parser.add_argument("--repo-dir", required=True, help="仓库数据目录路径")
    parser.add_argument(
        "--source",
        choices=["both", "openalex", "arxiv"],
        default="both",
        help="搜索来源（默认 both）",
    )
    parser.add_argument(
        "--limit", type=int, default=20, help="每个关键词每个来源的最大结果数"
    )
    args = parser.parse_args()

    repo_dir = Path(args.repo_dir)
    if not repo_dir.exists():
        print(f"[ERROR] 仓库目录不存在: {repo_dir}", file=sys.stderr)
        sys.exit(1)

    # 加载仓库配置
    config_file = repo_dir / "config.json"
    if not config_file.exists():
        print(f"[ERROR] 仓库配置不存在: {config_file}", file=sys.stderr)
        sys.exit(1)
    config = json.loads(config_file.read_text(encoding="utf-8"))

    # 文件路径
    keywords_file = repo_dir / "keywords.md"
    seen_file = repo_dir / "seen-ids.md"
    scope_file = repo_dir / "scope.conf"
    papers_file = repo_dir / "papers.jsonl"

    # 加载搜索范围
    scope = load_scope(str(scope_file) if scope_file.exists() else None)
    print(f"[INFO] 搜索范围: openalex_filter={scope['openalex_filter']}, arxiv_categories={scope['arxiv_categories']}", file=sys.stderr)

    # 加载关键词
    keywords = parse_keywords(str(keywords_file))
    if not keywords:
        print("[WARN] 无关键词，退出", file=sys.stderr)
        sys.exit(0)

    # 加载已见 ID
    seen_ids = load_seen_ids(str(seen_file))
    output_ids: set[str] = set()
    new_papers: list[dict] = []

    for kw in keywords:
        # OpenAlex
        if args.source in ("both", "openalex"):
            papers = search_openalex(kw, args.limit, scope["openalex_filter"])
            for p in papers:
                nid = p["normalized_id"]
                if nid in seen_ids or nid in output_ids:
                    continue
                output_ids.add(nid)
                new_papers.append(p)
            time.sleep(0.2)

        # arXiv
        if args.source in ("both", "arxiv"):
            papers = search_arxiv(kw, args.limit, scope["arxiv_categories"])
            for p in papers:
                nid = p["normalized_id"]
                if nid in seen_ids or nid in output_ids:
                    continue
                output_ids.add(nid)
                new_papers.append(p)
            time.sleep(1)

    if not new_papers:
        print("[INFO] 无新论文", file=sys.stderr)
        print("搜索完成，无新论文。")
        sys.exit(0)

    # 追加到 papers.jsonl
    with open(papers_file, "a", encoding="utf-8") as f:
        for p in new_papers:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    # 追加到 seen-ids.md
    with open(seen_file, "a", encoding="utf-8") as f:
        for p in new_papers:
            f.write(p["normalized_id"] + "\n")

    print(f"[INFO] 搜索完成，发现 {len(new_papers)} 篇新论文", file=sys.stderr)
    print(f"搜索完成：{len(new_papers)} 篇新论文已追加到 papers.jsonl。")
    for i, p in enumerate(new_papers[:10], 1):
        print(f"  {i}. [{p.get('year', '?')}] {p['title'][:60]}")
    if len(new_papers) > 10:
        print(f"  ... 及其他 {len(new_papers) - 10} 篇")


if __name__ == "__main__":
    main()
