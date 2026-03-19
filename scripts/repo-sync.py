#!/usr/bin/env python3
"""
Git 同步脚本 — git add + commit + push。

用法：
  uv run python3 repo-sync.py \
    --git-dir ~/.openclaw/workspace/paper-repos/awesome-gr-papers/git-repo \
    --message "Add 5 new papers"
"""

import argparse
import subprocess
import sys
from pathlib import Path


def run_git(git_dir: Path, *args, proxy: str | None = None) -> tuple[int, str]:
    """在指定目录执行 git 命令。"""
    env = None
    if proxy:
        import os
        env = os.environ.copy()
        env["http_proxy"] = proxy
        env["https_proxy"] = proxy

    cmd = ["git", "-C", str(git_dir)] + list(args)
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=120, env=env,
        )
        output = result.stdout.strip()
        if result.stderr.strip():
            output += "\n" + result.stderr.strip()
        return result.returncode, output
    except subprocess.TimeoutExpired:
        return 1, "命令超时"
    except Exception as e:
        return 1, str(e)


def main():
    parser = argparse.ArgumentParser(description="Git add + commit + push")
    parser.add_argument("--git-dir", required=True, help="Git 仓库目录")
    parser.add_argument("--message", default="Update papers", help="Commit message")
    parser.add_argument("--proxy", default=None, help="代理地址（用于 git push）")
    args = parser.parse_args()

    git_dir = Path(args.git_dir)
    if not git_dir.exists():
        print(f"[ERROR] Git 目录不存在: {git_dir}", file=sys.stderr)
        sys.exit(1)

    # 检查是否是 git 仓库
    git_meta = git_dir / ".git"
    if not git_meta.exists():
        print("[INFO] 初始化 Git 仓库...", file=sys.stderr)
        code, out = run_git(git_dir, "init")
        if code != 0:
            print(f"[ERROR] git init 失败: {out}", file=sys.stderr)
            sys.exit(1)
        # 初始化 LFS
        code, out = run_git(git_dir, "lfs", "install", "--local")
        if code != 0:
            print(f"[WARN] git lfs install 失败: {out}", file=sys.stderr)

    # git add
    code, out = run_git(git_dir, "add", "-A")
    if code != 0:
        print(f"[ERROR] git add 失败: {out}", file=sys.stderr)
        sys.exit(1)

    # 检查是否有变更
    code, out = run_git(git_dir, "status", "--porcelain")
    if code != 0:
        print(f"[ERROR] git status 失败: {out}", file=sys.stderr)
        sys.exit(1)
    if not out.strip():
        print("[INFO] 无变更需要提交", file=sys.stderr)
        print("无变更需要提交。")
        sys.exit(0)

    # git commit
    code, out = run_git(git_dir, "commit", "-m", args.message)
    if code != 0:
        print(f"[ERROR] git commit 失败: {out}", file=sys.stderr)
        sys.exit(1)
    print(f"[INFO] 已提交: {args.message}", file=sys.stderr)

    # git push（如果有远程）
    code, out = run_git(git_dir, "remote", "-v")
    if code == 0 and out.strip():
        # 确保 gh credential helper 已配置
        import shutil
        if shutil.which("gh"):
            subprocess.run(["gh", "auth", "setup-git"], capture_output=True, timeout=10)
        print("[INFO] 推送到远程...", file=sys.stderr)
        code, out = run_git(git_dir, "push", proxy=args.proxy)
        if code != 0:
            # 尝试设置上游
            code2, out2 = run_git(git_dir, "push", "--set-upstream", "origin", "main", proxy=args.proxy)
            if code2 != 0:
                print(f"[WARN] git push 失败: {out}\n{out2}", file=sys.stderr)
                print(f"提交成功，但推送失败。请手动检查远程配置。")
                sys.exit(0)
        print("[INFO] 推送成功", file=sys.stderr)
        print(f"同步完成：已提交并推送。")
    else:
        print("[INFO] 无远程仓库，仅提交", file=sys.stderr)
        print(f"同步完成：已提交（无远程仓库）。")


if __name__ == "__main__":
    main()
