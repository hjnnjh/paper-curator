#!/usr/bin/env python3
"""
图片生成脚本 — 通过 OpenRouter API 调用 Gemini 模型生成图片。

环境变量：
  OPENROUTER_API_KEY — OpenRouter API Key（必需）

用法：
  uv run python3 generate_image.py \
    --prompt "A futuristic banner for a paper collection about generative recommendation" \
    --output banner.png

  # 带输入图片（图生图）：
  uv run python3 generate_image.py \
    --prompt "Enhance this image as a GitHub repo banner" \
    --input-image input.png \
    --output banner.png
"""

import argparse
import base64
import json
import os
import sys
from pathlib import Path

import requests


def generate_image(
    prompt: str,
    output_path: str,
    input_image: str | None = None,
    model: str = "google/gemini-3.1-flash-image-preview",
    proxy: str | None = None,
) -> bool:
    """通过 OpenRouter API 生成图片。"""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        print("[ERROR] 环境变量 OPENROUTER_API_KEY 未设置", file=sys.stderr)
        return False

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    proxies = {"http": proxy, "https": proxy} if proxy else None

    # 构建消息
    content = []
    if input_image:
        input_path = Path(input_image)
        if not input_path.exists():
            print(f"[ERROR] 输入图片不存在: {input_image}", file=sys.stderr)
            return False
        img_data = base64.b64encode(input_path.read_bytes()).decode("utf-8")
        suffix = input_path.suffix.lower().lstrip(".")
        mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(suffix, "image/png")
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:{mime};base64,{img_data}"},
        })
    content.append({"type": "text", "text": prompt})

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": content}],
        "modalities": ["image", "text"],
    }

    try:
        print(f"[INFO] 请求 OpenRouter 生成图片...", file=sys.stderr)
        resp = requests.post(url, headers=headers, json=payload, timeout=120, proxies=proxies)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"[ERROR] API 请求失败: {e}", file=sys.stderr)
        return False

    # 提取图片 — OpenRouter 图片在 choices[0].message.images 数组中
    # 格式: data:image/png;base64,...
    images = []

    # 方式 1: images 字段
    message = data.get("choices", [{}])[0].get("message", {})
    if "images" in message:
        images = message["images"]

    # 方式 2: content 数组中的 image_url
    if not images and isinstance(message.get("content"), list):
        for part in message["content"]:
            if part.get("type") == "image_url":
                img_url = part.get("image_url", {}).get("url", "")
                if img_url:
                    images.append(img_url)

    # 方式 3: content 是字符串，可能包含 base64
    if not images and isinstance(message.get("content"), str):
        content_str = message["content"]
        if content_str.startswith("data:image"):
            images.append(content_str)

    if not images:
        print(f"[ERROR] API 返回中未找到图片数据", file=sys.stderr)
        print(f"[DEBUG] 响应: {json.dumps(data, ensure_ascii=False)[:500]}", file=sys.stderr)
        return False

    # 保存第一张图片
    img_item = images[0]
    # images 元素格式: {"type": "image_url", "image_url": {"url": "data:image/...;base64,..."}}
    # 或直接是 str "data:image/...;base64,..."
    if isinstance(img_item, dict):
        # 嵌套 image_url 格式
        if "image_url" in img_item and isinstance(img_item["image_url"], dict):
            img_data_uri = img_item["image_url"].get("url", "")
        else:
            img_data_uri = img_item.get("url", "") or img_item.get("b64_json", "")
    else:
        img_data_uri = str(img_item)

    if img_data_uri.startswith("data:"):
        # 去掉 data:image/png;base64, 前缀
        _, _, b64_data = img_data_uri.partition(",")
    else:
        b64_data = img_data_uri

    try:
        img_bytes = base64.b64decode(b64_data)
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(img_bytes)
        print(f"[INFO] 图片已保存: {output} ({len(img_bytes)} bytes)", file=sys.stderr)
        return True
    except Exception as e:
        print(f"[ERROR] 保存图片失败: {e}", file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(description="通过 OpenRouter + Gemini 生成图片")
    parser.add_argument("--prompt", required=True, help="生成提示词")
    parser.add_argument("--output", required=True, help="输出文件路径")
    parser.add_argument("--input-image", default=None, help="输入图片路径（图生图）")
    parser.add_argument(
        "--model",
        default="google/gemini-3.1-flash-image-preview",
        help="模型名称",
    )
    parser.add_argument("--proxy", default=None, help="代理地址")
    args = parser.parse_args()

    ok = generate_image(
        prompt=args.prompt,
        output_path=args.output,
        input_image=args.input_image,
        model=args.model,
        proxy=args.proxy,
    )
    if ok:
        print(f"图片生成成功：{args.output}")
    else:
        print("图片生成失败。")
        sys.exit(1)


if __name__ == "__main__":
    main()
