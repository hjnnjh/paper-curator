#!/usr/bin/env python3
"""
PDF 元数据提取与文件名格式化模块。

功能：
1. 从 PDF 文件的 /Info 字典中提取标题、作者、年份
2. 从文件名解析元数据（兜底方案）
3. 生成规范化的论文文件名
"""

import re
import sys
from pathlib import Path


def extract_pdf_metadata(pdf_path: str | Path) -> dict | None:
    """从 PDF 文件的元数据中提取标题、作者、年份。

    使用 PyPDF2 读取 /Info 字典。如果元数据缺失或质量差则返回 None。
    """
    try:
        from PyPDF2 import PdfReader
    except ImportError:
        print("[WARN] PyPDF2 未安装，跳过 PDF 元数据提取", file=sys.stderr)
        return None

    try:
        reader = PdfReader(str(pdf_path))
        info = reader.metadata
        if not info:
            return None

        title = info.title or ""
        author = info.author or ""

        # 过滤低质量标题（太短、是文件名、是乱码、是通用占位符）
        if not _is_valid_title(title, Path(pdf_path).stem):
            return None

        # 清理标题
        title = _clean_text(title)
        author = _clean_text(author)

        # 提取年份：先从 CreationDate，再从标题
        year = None
        creation_date = info.get("/CreationDate", "")
        if creation_date:
            year_match = re.search(r"(\d{4})", str(creation_date))
            if year_match:
                y = int(year_match.group(1))
                if 1990 <= y <= 2030:
                    year = y

        if not year:
            year_match = re.search(r"\b(20\d{2}|199\d)\b", title)
            if year_match:
                year = int(year_match.group(1))

        return {
            "title": title,
            "authors": author,
            "year": year,
        }

    except Exception as e:
        print(f"[WARN] PDF 元数据读取失败 ({pdf_path}): {e}", file=sys.stderr)
        return None


def _is_valid_title(title: str, filename_stem: str) -> bool:
    """判断 PDF 元数据中的标题是否有效。"""
    if not title or len(title.strip()) < 5:
        return False
    # 跳过与文件名完全相同的（说明只是复制了文件名）
    if title.strip() == filename_stem.strip():
        return False
    # 跳过通用占位符
    lower = title.lower().strip()
    if lower in ("untitled", "microsoft word", "document", "paper", "article"):
        return False
    # 跳过纯数字/纯标点
    if re.match(r"^[\d\s\-_.]+$", title):
        return False
    # 跳过看起来是 LaTeX 编译器生成的
    if lower.startswith("arxiv:") or lower.startswith("hal-"):
        return False
    return True


def _clean_text(text: str) -> str:
    """清理文本：规范化空白、移除控制字符。"""
    # 移除控制字符
    text = re.sub(r"[\x00-\x1f\x7f]", "", text)
    # 规范化空白
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_pdf_filename(filename: str) -> dict:
    """从 PDF 文件名提取元数据（兜底方案）。

    支持格式：
    - "2024NeurIPS_Title Here.pdf" -> year=2024, venue="NeurIPS", title="Title Here"
    - "2025Kuaishou_Some Paper.pdf" -> year=2025, venue="Kuaishou", title="Some Paper"
    - "Auto-Encoding Variational Bayes.pdf" -> year=None, title="Auto-Encoding Variational Bayes"
    - "202507Alibaba_GR-LLMs.pdf" -> year=2025, venue="Alibaba", title="GR-LLMs"
    """
    stem = Path(filename).stem

    # 格式 1: "YYYY[MM]机构/会议_标题"
    match = re.match(r"^(\d{4})(?:\d{2})?([A-Za-z\u4e00-\u9fff&]+)[_](.+)$", stem)
    if match:
        year = int(match.group(1))
        venue = match.group(2).strip()
        title = match.group(3).strip()
        return {"year": year, "venue": venue, "title": title}

    # 格式 2: 纯 "YYYY_标题"
    match = re.match(r"^(\d{4})[_\-\s](.+)$", stem)
    if match:
        year = int(match.group(1))
        title = match.group(2).strip()
        return {"year": year, "venue": "", "title": title}

    # 格式 3: 纯标题
    return {"year": None, "venue": "", "title": stem}


def extract_paper_metadata(pdf_path: str | Path) -> dict:
    """提取论文元数据：先尝试 PDF 元数据，失败则从文件名解析。

    返回: {"title": str, "authors": str, "year": int|None, "venue": str}
    """
    pdf_path = Path(pdf_path)

    # 优先尝试 PDF 元数据
    pdf_meta = extract_pdf_metadata(pdf_path)
    filename_meta = parse_pdf_filename(pdf_path.name)

    if pdf_meta:
        # PDF 元数据有效，但年份和 venue 可能从文件名补充
        result = {
            "title": pdf_meta["title"],
            "authors": pdf_meta.get("authors", ""),
            "year": pdf_meta.get("year") or filename_meta.get("year"),
            "venue": filename_meta.get("venue", ""),
        }
    else:
        # 使用文件名解析结果
        result = {
            "title": filename_meta["title"],
            "authors": "",
            "year": filename_meta.get("year"),
            "venue": filename_meta.get("venue", ""),
        }

    return result


def format_paper_filename(title: str, year: int | None = None, max_length: int = 80) -> str:
    """生成规范化的论文文件名（不含扩展名）。

    规则：
    1. 全角字符 → 半角
    2. 中文标点 → 英文标点
    3. 移除/替换文件系统非法字符
    4. 空格 → 连字符
    5. 连续特殊字符合并
    6. 在单词边界截断（不截半个单词）
    7. 格式: "YYYY_Clean-Title-Here"

    示例：
    >>> format_paper_filename("Breaking the Hourglass Phenomenon", 2024)
    '2024_Breaking-the-Hourglass-Phenomenon'
    >>> format_paper_filename("DAS：Dual-Aligned Semantic IDs", 2025)
    '2025_DAS-Dual-Aligned-Semantic-IDs'
    """
    # 全角 → 半角
    title = _fullwidth_to_halfwidth(title)
    # 中文标点 → 英文或移除
    title = _normalize_punctuation(title)
    # 移除文件系统非法字符
    title = re.sub(r'[<>"/\\|?*]', "", title)
    # 冒号替换为连字符（常见于论文标题 "Title: Subtitle"）
    title = re.sub(r"[:：]", "-", title)
    # 空格 → 连字符
    title = re.sub(r"\s+", "-", title)
    # 连续连字符/下划线合并
    title = re.sub(r"[-_]{2,}", "-", title)
    # 移除首尾连字符
    title = title.strip("-_")

    # 添加年份前缀
    year_prefix = f"{year}_" if year else ""
    full = f"{year_prefix}{title}"

    # 在单词边界截断
    if len(full) > max_length:
        full = _truncate_at_boundary(full, max_length)

    return full


def _fullwidth_to_halfwidth(text: str) -> str:
    """全角字符转半角。"""
    result = []
    for char in text:
        code = ord(char)
        # 全角ASCII (0xFF01~0xFF5E) → 半角 (0x0021~0x007E)
        if 0xFF01 <= code <= 0xFF5E:
            result.append(chr(code - 0xFEE0))
        # 全角空格
        elif code == 0x3000:
            result.append(" ")
        else:
            result.append(char)
    return "".join(result)


def _normalize_punctuation(text: str) -> str:
    """中文标点 → 英文标点或移除。"""
    replacements = {
        "：": ":", "；": ";", "，": ",", "。": ".",
        "（": "(", "）": ")", "【": "[", "】": "]",
        "「": "", "」": "", "《": "", "》": "",
        "、": ",", "—": "-", "–": "-",
        "\u200b": "",  # 零宽空格
    }
    for zh, en in replacements.items():
        text = text.replace(zh, en)
    return text


def _truncate_at_boundary(text: str, max_length: int) -> str:
    """在单词边界截断，不截半个单词。"""
    if len(text) <= max_length:
        return text
    # 找到 max_length 之前最后一个分隔符
    truncated = text[:max_length]
    last_sep = max(truncated.rfind("-"), truncated.rfind("_"), truncated.rfind(" "))
    if last_sep > max_length * 0.5:  # 至少保留一半长度
        return truncated[:last_sep].rstrip("-_")
    return truncated.rstrip("-_")
