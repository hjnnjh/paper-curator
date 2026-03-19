#!/usr/bin/env python3
"""
论文清理脚本 — 从 papers.jsonl、seen-ids.md 移除指定论文，并删除对应 PDF。

用法：
  uv run python3 repo-cleanup.py \
    --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers \
    --ids "openalex:W123" "arxiv:2301.12345"

  # 从 stdin 读取 ID
  echo -e "openalex:W123\\narxiv:2301.12345" | \
    uv run python3 repo-cleanup.py \
      --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers \
      --from-stdin

  # 保留 seen-ids（防止下次再搜到已删除的论文）
  uv run python3 repo-cleanup.py \
    --repo-dir ... --ids "..." --keep-seen
"""

import argparse
import json
import re
import sys
from pathlib import Path


def format_paper_filename(title: str, year: int | None = None, max_length: int = 80) -> str:
    """生成规范化文件名（与 pdf_metadata.py 保持一致）。"""
    # 全角→半角
    result = []
    for char in title:
        code = ord(char)
        if 0xFF01 <= code <= 0xFF5E:
            result.append(chr(code - 0xFEE0))
        elif code == 0x3000:
            result.append(" ")
        else:
            result.append(char)
    title = "".join(result)

    # 中文标点
    for zh, en in {"：": ":", "；": ";", "，": ",", "。": ".", "（": "(", "）": ")",
                    "【": "[", "】": "]", "、": ",", "—": "-", "–": "-"}.items():
        title = title.replace(zh, en)

    title = re.sub(r'[<>"/\\|?*]', "", title)
    title = re.sub(r"[:：]", "-", title)
    title = re.sub(r"\s+", "-", title)
    title = re.sub(r"[-_]{2,}", "-", title)
    title = title.strip("-_")

    year_prefix = f"{year}_" if year else ""
    full = f"{year_prefix}{title}"

    if len(full) > max_length:
        truncated = full[:max_length]
        last_sep = max(truncated.rfind("-"), truncated.rfind("_"), truncated.rfind(" "))
        if last_sep > max_length * 0.5:
            full = truncated[:last_sep].rstrip("-_")
        else:
            full = truncated.rstrip("-_")

    return full


def remove_from_papers_jsonl(papers_file: Path, ids_to_remove: set[str]) -> tuple[int, list[dict]]:
    """从 papers.jsonl 移除指定 ID，返回 (移除数, 被移除的论文列表)。"""
    if not papers_file.exists():
        return 0, []

    remaining = []
    removed_papers = []
    for line in papers_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            paper = json.loads(line)
        except json.JSONDecodeError:
            remaining.append(line)
            continue

        if paper.get("normalized_id", "") in ids_to_remove:
            removed_papers.append(paper)
        else:
            remaining.append(json.dumps(paper, ensure_ascii=False))

    papers_file.write_text("\n".join(remaining) + "\n" if remaining else "", encoding="utf-8")
    return len(removed_papers), removed_papers


def remove_from_seen_ids(seen_file: Path, ids_to_remove: set[str]) -> int:
    """从 seen-ids.md 移除指定 ID。"""
    if not seen_file.exists():
        return 0

    lines = seen_file.read_text(encoding="utf-8").splitlines()
    new_lines = []
    removed = 0

    for line in lines:
        stripped = line.strip()
        if stripped in ids_to_remove:
            removed += 1
            continue
        new_lines.append(line)

    seen_file.write_text("\n".join(new_lines) + "\n" if new_lines else "", encoding="utf-8")
    return removed


def remove_from_reviewed_ids(reviewed_file: Path, ids_to_remove: set[str]) -> int:
    """从 reviewed-ids.md 移除指定 ID。"""
    if not reviewed_file.exists():
        return 0

    lines = reviewed_file.read_text(encoding="utf-8").splitlines()
    new_lines = []
    removed = 0

    for line in lines:
        stripped = line.strip()
        if stripped in ids_to_remove:
            removed += 1
            continue
        new_lines.append(line)

    reviewed_file.write_text("\n".join(new_lines) + "\n" if new_lines else "", encoding="utf-8")
    return removed


def delete_pdfs(removed_papers: list[dict], git_dir: Path) -> int:
    """删除对应的 PDF 文件。"""
    if not git_dir.exists():
        return 0

    papers_dir = git_dir / "papers"
    if not papers_dir.exists():
        return 0

    deleted = 0
    for paper in removed_papers:
        title = paper.get("title", "")
        year = paper.get("year")
        expected_stem = format_paper_filename(title, year)

        for pdf in papers_dir.rglob("*.pdf"):
            if pdf.stem == expected_stem:
                pdf.unlink()
                deleted += 1
                print(f"[INFO] 删除 PDF: {pdf.relative_to(git_dir)}", file=sys.stderr)
                break

    return deleted


def main():
    parser = argparse.ArgumentParser(description="从论文仓库移除指定论文")
    parser.add_argument("--repo-dir", required=True, help="仓库数据目录")
    parser.add_argument("--ids", nargs="*", default=[], help="要移除的论文 ID 列表")
    parser.add_argument("--from-stdin", action="store_true", help="从 stdin 读取 ID")
    parser.add_argument("--keep-seen", action="store_true",
                        help="保留 seen-ids（防止下次再搜到）")
    parser.add_argument("--no-delete-pdf", action="store_true",
                        help="不删除 PDF 文件（仅移除元数据）")
    args = parser.parse_args()

    ids = set(args.ids)
    if args.from_stdin:
        for line in sys.stdin:
            line = line.strip()
            if line and not line.startswith("#"):
                ids.add(line)

    if not ids:
        print("[INFO] 未指定要移除的 ID", file=sys.stderr)
        print("请指定要移除的论文 ID。")
        sys.exit(0)

    repo_dir = Path(args.repo_dir)
    papers_file = repo_dir / "papers.jsonl"
    seen_file = repo_dir / "seen-ids.md"
    reviewed_file = repo_dir / "reviewed-ids.md"
    git_dir = repo_dir / "git-repo"

    # 从 papers.jsonl 移除
    papers_removed, removed_papers = remove_from_papers_jsonl(papers_file, ids)
    print(f"[INFO] papers.jsonl: 移除 {papers_removed} 条", file=sys.stderr)

    # 从 seen-ids.md 移除（除非 --keep-seen）
    seen_removed = 0
    if not args.keep_seen:
        seen_removed = remove_from_seen_ids(seen_file, ids)
        print(f"[INFO] seen-ids.md: 移除 {seen_removed} 条", file=sys.stderr)

    # 从 reviewed-ids.md 移除
    review_removed = remove_from_reviewed_ids(reviewed_file, ids)

    # 删除 PDF
    pdf_deleted = 0
    if not args.no_delete_pdf and removed_papers:
        pdf_deleted = delete_pdfs(removed_papers, git_dir)
        print(f"[INFO] PDF: 删除 {pdf_deleted} 个", file=sys.stderr)

    # stdout 输出结果
    parts = [f"元数据 {papers_removed} 条"]
    if not args.keep_seen:
        parts.append(f"seen-ids {seen_removed} 条")
    if pdf_deleted:
        parts.append(f"PDF {pdf_deleted} 个")
    print(f"清理完成：移除 {', '.join(parts)}。")
    if args.keep_seen:
        print("（seen-ids 已保留，下次搜索不会再搜到这些论文）")


if __name__ == "__main__":
    main()
