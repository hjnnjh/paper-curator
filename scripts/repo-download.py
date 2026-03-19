#!/usr/bin/env python3
"""
PDF 下载脚本 — 从 papers.jsonl 中下载未下载的 PDF 到 git-repo/papers/ 目录。

优先从 arXiv 下载，其次尝试 DOI 链接。

用法：
  uv run python3 repo-download.py \
    --repo-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers \
    --git-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers/git-repo \
    --max-downloads 20
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests

from pdf_metadata import format_paper_filename


def get_arxiv_pdf_url(normalized_id: str) -> str | None:
    """从 normalized_id 提取 arXiv PDF URL。"""
    if normalized_id.startswith("arxiv:"):
        arxiv_id = normalized_id[len("arxiv:"):]
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    return None


def sanitize_filename(name: str) -> str:
    """将文件名中的非法字符替换为下划线。"""
    return re.sub(r'[<>:"/\\|?*]', "_", name).strip()


def classify_paper(paper: dict, categories: list[str]) -> str:
    """根据论文内容简单分类。默认归入第一个分类或 Others。"""
    # 如果论文已有 category 字段（本地导入的），直接使用
    if paper.get("category"):
        return paper["category"]
    # 默认使用第一个分类
    if categories:
        return categories[0]
    return "Others"


def download_pdf(url: str, dest: Path, proxy: str | None = None, timeout: int = 60) -> bool:
    """下载 PDF 文件。"""
    proxies = {"http": proxy, "https": proxy} if proxy else None
    try:
        resp = requests.get(url, timeout=timeout, proxies=proxies, stream=True)
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        # 有些服务器返回 HTML 而非 PDF
        if "html" in content_type.lower() and "pdf" not in content_type.lower():
            print(f"[WARN] 非 PDF 响应 ({content_type}): {url}", file=sys.stderr)
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        # 验证文件大小
        if dest.stat().st_size < 1024:
            print(f"[WARN] 文件太小（可能不是有效 PDF）: {dest}", file=sys.stderr)
            dest.unlink()
            return False
        return True
    except Exception as e:
        print(f"[WARN] 下载失败 ({url}): {e}", file=sys.stderr)
        if dest.exists():
            dest.unlink()
        return False


def main():
    parser = argparse.ArgumentParser(description="下载论文 PDF 到 Git 仓库")
    parser.add_argument("--repo-dir", required=True, help="仓库数据目录")
    parser.add_argument("--git-dir", default=None, help="Git 仓库目录（默认 repo-dir/git-repo）")
    parser.add_argument("--max-downloads", type=int, default=50, help="最大下载数（默认 50）")
    parser.add_argument("--proxy", default=None, help="代理地址（如 http://127.0.0.1:7890）")
    args = parser.parse_args()

    repo_dir = Path(args.repo_dir)
    git_dir = Path(args.git_dir) if args.git_dir else repo_dir / "git-repo"
    papers_file = repo_dir / "papers.jsonl"
    config_file = repo_dir / "config.json"

    if not papers_file.exists():
        print("[ERROR] papers.jsonl 不存在", file=sys.stderr)
        sys.exit(1)

    # 加载配置
    categories = ["Others"]
    if config_file.exists():
        config = json.loads(config_file.read_text(encoding="utf-8"))
        categories = config.get("categories", ["Others"])

    # 读取所有论文
    papers = []
    for line in papers_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            papers.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    # 扫描已下载的 PDF
    existing_pdfs = set()
    papers_dir = git_dir / "papers"
    if papers_dir.exists():
        for pdf in papers_dir.rglob("*.pdf"):
            existing_pdfs.add(pdf.stem.lower())

    downloaded = 0
    skipped = 0
    failed = 0

    for paper in papers:
        if downloaded >= args.max_downloads:
            break

        nid = paper.get("normalized_id", "")
        title = paper.get("title", "")
        year = paper.get("year")

        # 跳过已有本地路径的（本地导入的已经复制过了）
        if paper.get("local_path"):
            continue

        # 构建目标文件名（规范化格式）
        dest_stem = format_paper_filename(title, year)

        # 检查是否已下载
        if dest_stem.lower() in existing_pdfs:
            skipped += 1
            continue

        # 确定分类和目标路径
        category = classify_paper(paper, categories)
        safe_cat = sanitize_filename(category)
        dest = git_dir / "papers" / safe_cat / f"{dest_stem}.pdf"
        dest.parent.mkdir(parents=True, exist_ok=True)

        # 尝试下载
        pdf_url = get_arxiv_pdf_url(nid)
        if pdf_url:
            print(f"[INFO] 下载 arXiv PDF: {title[:50]}...", file=sys.stderr)
            if download_pdf(pdf_url, dest, proxy=args.proxy):
                downloaded += 1
                time.sleep(1)  # arXiv 速率控制
                continue

        # 如果有 DOI，尝试通过 DOI 获取（Unpaywall API）
        doi = paper.get("doi", "")
        if doi:
            unpaywall_url = f"https://api.unpaywall.org/v2/{doi}?email=openclaw-literature@example.com"
            try:
                resp = requests.get(unpaywall_url, timeout=15, proxies={"http": args.proxy, "https": args.proxy} if args.proxy else None)
                if resp.ok:
                    data = resp.json()
                    oa_url = data.get("best_oa_location", {})
                    pdf_link = oa_url.get("url_for_pdf") if oa_url else None
                    if pdf_link:
                        print(f"[INFO] 下载 OA PDF: {title[:50]}...", file=sys.stderr)
                        if download_pdf(pdf_link, dest, proxy=args.proxy):
                            downloaded += 1
                            time.sleep(0.5)
                            continue
            except Exception:
                pass

        failed += 1
        print(f"[WARN] 无法下载: {title[:60]}", file=sys.stderr)

    print(f"[INFO] 下载完成: {downloaded} 成功, {skipped} 跳过, {failed} 失败", file=sys.stderr)
    print(f"PDF 下载完成：{downloaded} 个新文件，{skipped} 个已存在，{failed} 个失败。")


if __name__ == "__main__":
    main()
