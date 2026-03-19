#!/usr/bin/env python3
"""
论文相关性审查脚本 — 检查 papers.jsonl 中的论文是否与仓库主题匹配。

两种模式：
1. 自动模式（--auto）：基于关键词匹配自动过滤，适用于 Cron Job
2. 报告模式（默认）：输出审查报告到 stdout，供 Agent/用户判断

用法：
  # 报告模式：输出审查报告供 Agent 判断
  uv run python3 repo-review.py \
    --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers

  # 自动模式：自动移除标题/摘要中不含任何关键词的论文
  uv run python3 repo-review.py \
    --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers \
    --auto

  # 只审查最近新增的（未审查过的）
  uv run python3 repo-review.py \
    --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers \
    --unreviewed-only
"""

import argparse
import json
import re
import sys
from pathlib import Path


def load_papers(papers_file: Path) -> list[dict]:
    """加载 papers.jsonl。"""
    papers = []
    if not papers_file.exists():
        return papers
    for line in papers_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            papers.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return papers


def load_keywords(keywords_file: Path) -> list[str]:
    """加载关键词列表。"""
    keywords = []
    if not keywords_file.exists():
        return keywords
    for line in keywords_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        keywords.append(line.lower())
    return keywords


def load_reviewed_ids(reviewed_file: Path) -> set[str]:
    """加载已审查 ID 集合。"""
    if not reviewed_file.exists():
        return set()
    ids = set()
    for line in reviewed_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            ids.add(line)
    return ids


def check_relevance(paper: dict, keywords: list[str]) -> tuple[str, float]:
    """基于关键词匹配检查论文相关性。

    返回: (级别, 匹配分数)
    级别: "relevant" | "marginal" | "irrelevant"
    匹配分数: 0.0 ~ 1.0
    """
    title = (paper.get("title") or "").lower()
    abstract = (paper.get("abstract") or "").lower()
    text = f"{title} {abstract}"

    if not keywords:
        return "relevant", 1.0

    # 计算匹配的关键词数
    matched = 0
    for kw in keywords:
        # 关键词可能是多词短语，检查是否作为子串出现
        kw_words = kw.split()
        if len(kw_words) == 1:
            # 单词关键词：检查词边界匹配
            if re.search(r'\b' + re.escape(kw) + r'\b', text):
                matched += 1
        else:
            # 多词短语：检查所有词是否在文本中出现（不要求连续）
            all_found = all(w in text for w in kw_words)
            if all_found:
                matched += 1

    score = matched / len(keywords) if keywords else 0

    # 本地导入的论文默认视为相关
    if paper.get("source") == "local":
        return "relevant", max(score, 0.5)

    if score >= 0.15:  # 至少匹配 15% 的关键词
        return "relevant", score
    elif score > 0:
        return "marginal", score
    else:
        return "irrelevant", 0.0


def main():
    parser = argparse.ArgumentParser(description="审查论文相关性")
    parser.add_argument("--repo-dir", required=True, help="仓库数据目录")
    parser.add_argument("--auto", action="store_true",
                        help="自动模式：直接移除 irrelevant 论文（不等确认）")
    parser.add_argument("--unreviewed-only", action="store_true",
                        help="只审查未审查过的论文")
    parser.add_argument("--keep-seen", action="store_true",
                        help="移除时保留 seen-ids（防止再次搜到）")
    args = parser.parse_args()

    repo_dir = Path(args.repo_dir)
    papers_file = repo_dir / "papers.jsonl"
    keywords_file = repo_dir / "keywords.md"
    reviewed_file = repo_dir / "reviewed-ids.md"

    if not papers_file.exists():
        print("[ERROR] papers.jsonl 不存在", file=sys.stderr)
        sys.exit(1)

    papers = load_papers(papers_file)
    keywords = load_keywords(keywords_file)

    if not keywords:
        print("[WARN] 无关键词，无法进行相关性审查", file=sys.stderr)
        print("请先配置 keywords.md。")
        sys.exit(0)

    # 过滤已审查的
    reviewed_ids = set()
    if args.unreviewed_only:
        reviewed_ids = load_reviewed_ids(reviewed_file)

    # 审查每篇论文
    relevant = []
    marginal = []
    irrelevant = []

    for p in papers:
        nid = p.get("normalized_id", "")
        if args.unreviewed_only and nid in reviewed_ids:
            continue

        level, score = check_relevance(p, keywords)
        entry = {**p, "_relevance": level, "_score": score}

        if level == "relevant":
            relevant.append(entry)
        elif level == "marginal":
            marginal.append(entry)
        else:
            irrelevant.append(entry)

    total_reviewed = len(relevant) + len(marginal) + len(irrelevant)

    if total_reviewed == 0:
        print("无需审查的论文（全部已审查或 papers.jsonl 为空）。")
        sys.exit(0)

    # 自动模式：直接移除 irrelevant
    if args.auto and irrelevant:
        ids_to_remove = [p["normalized_id"] for p in irrelevant]
        # 输出将被移除的论文（简要）
        print(f"[AUTO] 自动移除 {len(irrelevant)} 篇不相关论文：", file=sys.stderr)
        for p in irrelevant[:10]:
            print(f"  - {p.get('title', '')[:60]}", file=sys.stderr)
        if len(irrelevant) > 10:
            print(f"  ... 及其他 {len(irrelevant) - 10} 篇", file=sys.stderr)

        # 调用 repo-cleanup.py
        import subprocess
        script_dir = Path(__file__).parent
        cleanup_cmd = [
            "uv", "run", "python3", str(script_dir / "repo-cleanup.py"),
            "--repo-dir", str(repo_dir),
            "--ids",
        ] + ids_to_remove
        if args.keep_seen:
            cleanup_cmd.append("--keep-seen")
        result = subprocess.run(cleanup_cmd, capture_output=True, text=True,
                                cwd=str(script_dir), timeout=120)
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)

        # 记录已审查的 ID（包括保留的）
        all_reviewed = [p["normalized_id"] for p in relevant + marginal]
        _update_reviewed_ids(reviewed_file, all_reviewed)

        print(f"自动审查完成：保留 {len(relevant)} 篇相关 + {len(marginal)} 篇边缘，移除 {len(irrelevant)} 篇不相关。")
        return

    # 报告模式：输出审查报告
    print(f"## 论文相关性审查报告（共 {total_reviewed} 篇）\n")
    print(f"关键词：{', '.join(keywords[:10])}\n")

    if relevant:
        print(f"### ✅ 相关（{len(relevant)} 篇）\n")
        for p in relevant:
            year = p.get("year", "?")
            title = p.get("title", "")
            score = p.get("_score", 0)
            print(f"  - [{year}] {title} (匹配度: {score:.0%})")
        print()

    if marginal:
        print(f"### ⚠️ 边缘相关（{len(marginal)} 篇）\n")
        for p in marginal:
            year = p.get("year", "?")
            title = p.get("title", "")
            nid = p.get("normalized_id", "")
            score = p.get("_score", 0)
            print(f"  - [{year}] {title}")
            print(f"    ID: {nid} | 匹配度: {score:.0%}")
        print()

    if irrelevant:
        print(f"### ❌ 建议移除（{len(irrelevant)} 篇）\n")
        for p in irrelevant:
            year = p.get("year", "?")
            title = p.get("title", "")
            nid = p.get("normalized_id", "")
            print(f"  - [{year}] {title}")
            print(f"    ID: {nid}")
        print()

    if irrelevant:
        print(f"共 {len(irrelevant)} 篇建议移除。请确认后使用 repo-cleanup.py 清理。")
    else:
        print("所有论文与仓库主题相关，无需清理。")

    # 记录已审查 ID
    all_ids = [p["normalized_id"] for p in relevant + marginal + irrelevant]
    _update_reviewed_ids(reviewed_file, all_ids)


def _update_reviewed_ids(reviewed_file: Path, ids: list[str]):
    """追加已审查 ID。"""
    existing = set()
    if reviewed_file.exists():
        for line in reviewed_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                existing.add(line)
    new_ids = [i for i in ids if i not in existing]
    if new_ids:
        with open(reviewed_file, "a", encoding="utf-8") as f:
            for nid in new_ids:
                f.write(nid + "\n")


if __name__ == "__main__":
    main()
