#!/usr/bin/env python3
"""
自动更新组合脚本 — collect → download → readme → sync。

用法：
  # 更新所有仓库：
  uv run python3 repo-auto-update.py \
    --base-dir ~/.openclaw/workspace/paper-repos

  # 更新指定仓库：
  uv run python3 repo-auto-update.py \
    --base-dir ~/.openclaw/workspace/paper-repos \
    --repo-slug awesome-gr-papers
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def run_script(script_dir: Path, script_name: str, args: list[str]) -> tuple[int, str]:
    """运行同目录下的 Python 脚本。"""
    script = script_dir / script_name
    cmd = ["uv", "run", "python3", str(script)] + args
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=300, cwd=str(script_dir),
        )
        output = result.stdout.strip()
        if result.stderr.strip():
            # stderr 包含 INFO/WARN 日志
            for line in result.stderr.strip().splitlines():
                print(line, file=sys.stderr)
        return result.returncode, output
    except subprocess.TimeoutExpired:
        return 1, "脚本执行超时"
    except Exception as e:
        return 1, str(e)


def update_repo(script_dir: Path, repo_dir: Path, proxy: str | None = None) -> bool:
    """更新单个仓库：collect → download → readme → sync。"""
    git_dir = repo_dir / "git-repo"
    slug = repo_dir.name

    print(f"\n{'=' * 60}", file=sys.stderr)
    print(f"[INFO] 开始更新仓库: {slug}", file=sys.stderr)
    print(f"{'=' * 60}", file=sys.stderr)

    # Step 1: collect
    print(f"[STEP 1/5] 搜索新论文...", file=sys.stderr)
    code, out = run_script(script_dir, "repo-collect.py", [
        "--repo-dir", str(repo_dir),
        "--limit", "20",
    ])
    if code != 0:
        print(f"[ERROR] 搜索失败: {out}", file=sys.stderr)
        return False
    print(out)

    # Step 2: review (auto mode)
    print(f"[STEP 2/5] 自动审查相关性...", file=sys.stderr)
    code, out = run_script(script_dir, "repo-review.py", [
        "--repo-dir", str(repo_dir),
        "--auto",
        "--unreviewed-only",
        "--keep-seen",
    ])
    if code != 0:
        print(f"[WARN] 审查失败: {out}", file=sys.stderr)
    print(out)

    # Step 3: download
    print(f"[STEP 3/5] 下载 PDF...", file=sys.stderr)
    download_args = [
        "--repo-dir", str(repo_dir),
        "--git-dir", str(git_dir),
        "--max-downloads", "20",
    ]
    if proxy:
        download_args.extend(["--proxy", proxy])
    code, out = run_script(script_dir, "repo-download.py", download_args)
    if code != 0:
        print(f"[WARN] 下载有失败: {out}", file=sys.stderr)
    print(out)

    # Step 3: readme
    print(f"[STEP 4/5] 更新 README...", file=sys.stderr)
    code, out = run_script(script_dir, "repo-readme.py", [
        "--repo-dir", str(repo_dir),
        "--git-dir", str(git_dir),
        "--mode", "update",
    ])
    if code != 0:
        print(f"[ERROR] README 生成失败: {out}", file=sys.stderr)
        return False
    print(out)

    # Step 4: sync
    print(f"[STEP 5/5] Git 同步...", file=sys.stderr)
    today = datetime.now().strftime("%Y-%m-%d")
    sync_args = [
        "--git-dir", str(git_dir),
        "--message", f"Auto-update {today}",
    ]
    if proxy:
        sync_args.extend(["--proxy", proxy])
    code, out = run_script(script_dir, "repo-sync.py", sync_args)
    if code != 0:
        print(f"[WARN] 同步失败: {out}", file=sys.stderr)
    print(out)

    return True


def main():
    parser = argparse.ArgumentParser(description="自动更新论文仓库（collect→download→readme→sync）")
    parser.add_argument(
        "--base-dir",
        default=None,
        help="数据根目录（默认 ~/.openclaw/workspace/paper-repos/）",
    )
    parser.add_argument("--repo-slug", default=None, help="只更新指定仓库")
    parser.add_argument("--proxy", default=None, help="代理地址")
    args = parser.parse_args()

    base_dir = Path(args.base_dir) if args.base_dir else Path.home() / ".openclaw" / "workspace" / "paper-repos"
    repos_file = base_dir / "repos.json"
    script_dir = Path(__file__).parent

    if not repos_file.exists():
        print("[ERROR] repos.json 不存在，请先用 repo-init.py 创建仓库", file=sys.stderr)
        sys.exit(1)

    repos = json.loads(repos_file.read_text(encoding="utf-8"))

    if args.repo_slug:
        repos = [r for r in repos if r.get("slug") == args.repo_slug]
        if not repos:
            print(f"[ERROR] 仓库 {args.repo_slug} 不在注册表中", file=sys.stderr)
            sys.exit(1)

    success = 0
    failed = 0

    for repo_info in repos:
        slug = repo_info.get("slug", "")
        repo_dir = base_dir / slug
        if not repo_dir.exists():
            print(f"[WARN] 仓库目录不存在，跳过: {slug}", file=sys.stderr)
            failed += 1
            continue

        ok = update_repo(script_dir, repo_dir, proxy=args.proxy)
        if ok:
            success += 1
        else:
            failed += 1

    print(f"\n自动更新完成：{success} 成功，{failed} 失败（共 {len(repos)} 个仓库）。")


if __name__ == "__main__":
    main()
