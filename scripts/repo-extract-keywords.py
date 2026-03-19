#!/usr/bin/env python3
"""
关键词提取脚本 — 从 papers.jsonl 中的论文标题自动提取关注领域和搜索关键词。

工作方式：
  1. 读取 papers.jsonl 中所有论文标题
  2. 按分类分组统计
  3. 输出结构化的标题列表和基础词频分析到 stdout
  4. Agent 基于输出内容用 LLM 总结生成搜索关键词，写入 keywords.md

用法：
  uv run python3 repo-extract-keywords.py \
    --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers

  # 仅分析不更新 keywords.md（默认行为）：
  uv run python3 repo-extract-keywords.py --repo-dir <path>

  # 同时输出建议关键词到 keywords.md（需 Agent 确认）：
  uv run python3 repo-extract-keywords.py --repo-dir <path> --write-suggestions
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

# 学术论文中的停用词（不应作为关键词）
STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "are", "was", "were", "be",
    "been", "being", "have", "has", "had", "do", "does", "did", "will",
    "would", "shall", "should", "may", "might", "must", "can", "could",
    "that", "this", "these", "those", "it", "its", "not", "no", "nor",
    "so", "if", "then", "than", "too", "very", "just", "about", "above",
    "after", "again", "all", "also", "am", "any", "because", "before",
    "between", "both", "each", "few", "more", "most", "other", "our",
    "out", "own", "same", "some", "such", "through", "under", "until",
    "up", "we", "what", "when", "where", "which", "while", "who", "why",
    "how", "into", "over", "new", "via", "using", "based", "towards",
    # 论文标题常见动词
    "learning", "modeling", "leveraging", "exploring", "enhancing",
    "improving", "understanding", "rethinking", "revisiting",
    # 论文标题常见泛化词
    "approach", "method", "model", "framework", "system", "study",
    "analysis", "survey", "review", "paper", "report", "technical",
    "preliminary", "case", "end-to-end", "large-scale",
}


def load_papers(papers_file: Path) -> list[dict]:
    """从 papers.jsonl 加载论文。"""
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


def extract_title_tokens(title: str) -> list[str]:
    """从标题中提取有意义的词汇（小写、去停用词）。"""
    # 分词：按空格和标点
    tokens = re.findall(r"[a-zA-Z][\w-]*[a-zA-Z]|[a-zA-Z]{2,}", title)
    # 小写化、过滤停用词和太短的词
    return [t.lower() for t in tokens if t.lower() not in STOP_WORDS and len(t) >= 3]


def extract_bigrams(tokens: list[str]) -> list[str]:
    """提取有意义的二元组合（可能构成关键短语）。"""
    bigrams = []
    for i in range(len(tokens) - 1):
        bigram = f"{tokens[i]} {tokens[i+1]}"
        bigrams.append(bigram)
    return bigrams


def analyze_papers(papers: list[dict]) -> dict:
    """分析论文集合，提取关键词频统计。"""
    # 按分类分组
    by_category = defaultdict(list)
    for p in papers:
        cat = p.get("category", "Others")
        by_category[cat].append(p)

    # 全局词频
    all_tokens = []
    all_bigrams = []
    for p in papers:
        title = p.get("title", "")
        tokens = extract_title_tokens(title)
        all_tokens.extend(tokens)
        all_bigrams.extend(extract_bigrams(tokens))

    token_freq = Counter(all_tokens)
    bigram_freq = Counter(all_bigrams)

    # 过滤低频词
    significant_tokens = {word: count for word, count in token_freq.items() if count >= 2}
    significant_bigrams = {bg: count for bg, count in bigram_freq.items() if count >= 2}

    return {
        "by_category": dict(by_category),
        "token_freq": significant_tokens,
        "bigram_freq": significant_bigrams,
        "total": len(papers),
    }


def generate_keyword_suggestions(analysis: dict) -> list[str]:
    """基于词频分析生成关键词建议（基础 TF 方法）。"""
    suggestions = []

    # 取 top 二元组合作为短语关键词
    bigrams = sorted(analysis["bigram_freq"].items(), key=lambda x: x[1], reverse=True)
    for bg, count in bigrams[:15]:
        suggestions.append(bg)

    # 补充高频单词
    tokens = sorted(analysis["token_freq"].items(), key=lambda x: x[1], reverse=True)
    for word, count in tokens[:10]:
        # 跳过已在二元组中出现的
        if not any(word in s for s in suggestions):
            suggestions.append(word)

    return suggestions[:20]


def main():
    parser = argparse.ArgumentParser(description="从论文标题提取关注领域和关键词建议")
    parser.add_argument("--repo-dir", required=True, help="仓库数据目录")
    parser.add_argument("--write-suggestions", action="store_true",
                        help="将建议关键词追加到 keywords.md（需 Agent 确认）")
    args = parser.parse_args()

    repo_dir = Path(args.repo_dir)
    papers_file = repo_dir / "papers.jsonl"

    if not papers_file.exists():
        print("[ERROR] papers.jsonl 不存在", file=sys.stderr)
        sys.exit(1)

    papers = load_papers(papers_file)
    if not papers:
        print("papers.jsonl 为空，无法分析。")
        sys.exit(0)

    analysis = analyze_papers(papers)

    # 输出结构化分析结果
    print(f"## 论文集合分析（共 {analysis['total']} 篇）\n")

    # 按分类输出标题
    print("### 按分类查看\n")
    for cat, cat_papers in analysis["by_category"].items():
        print(f"**{cat}**（{len(cat_papers)} 篇）：")
        for p in cat_papers:
            year = p.get("year", "?")
            title = p.get("title", "")
            print(f"  - [{year}] {title}")
        print()

    # 高频词汇
    print("### 高频词汇（出现 ≥ 2 次）\n")
    tokens = sorted(analysis["token_freq"].items(), key=lambda x: x[1], reverse=True)
    for word, count in tokens[:30]:
        print(f"  {word}: {count}")
    print()

    # 高频短语
    print("### 高频短语（出现 ≥ 2 次）\n")
    bigrams = sorted(analysis["bigram_freq"].items(), key=lambda x: x[1], reverse=True)
    for bg, count in bigrams[:20]:
        print(f"  {bg}: {count}")
    print()

    # 关键词建议
    suggestions = generate_keyword_suggestions(analysis)
    print("### 建议关键词\n")
    for i, kw in enumerate(suggestions, 1):
        print(f"  {i}. {kw}")
    print()

    # 写入 keywords.md
    if args.write_suggestions and suggestions:
        keywords_file = repo_dir / "keywords.md"
        existing = ""
        if keywords_file.exists():
            existing = keywords_file.read_text(encoding="utf-8")

        # 追加建议（带注释标记）
        new_section = "\n# === 以下由 repo-extract-keywords.py 自动生成 ===\n"
        for kw in suggestions:
            if kw not in existing:
                new_section += f"{kw}\n"
        keywords_file.write_text(existing + new_section, encoding="utf-8")
        print(f"[INFO] 已追加 {len(suggestions)} 条建议到 keywords.md", file=sys.stderr)

    print("请基于以上分析结果，结合你对该领域的理解，为 keywords.md 生成精准的搜索关键词。")
    print("建议关注：高频短语中反映核心研究方向的组合，避免过于宽泛的单词。")


if __name__ == "__main__":
    main()
