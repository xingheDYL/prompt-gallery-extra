#!/usr/bin/env python3
"""
聚合 4 个顶级开源 AI 生图提示词仓库，生成统一轻量化索引与按源分片提示词，
供「星河画廊」iOS 客户端多源融合使用。

聚合源：
  1. songguoxs/gpt4o-image-prompts        (data/prompts.json)
  2. PicoTrex/Awesome-Nano-Banana-images  (README.md)
  3. YouMind-OpenLab/awesome-nano-banana-pro-prompts (README_zh.md)
  4. jqy-yo/awesome-gpt-image-2-prompts   (data/prompts.jsonl)
"""

import datetime
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PROMPTS_DIR = DOCS / "prompts"
UA = "XinghePromptGalleryAggregator/1.0"


def fetch_text(url: str, timeout: int = 45) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clean_text(s: str) -> str:
    if not s:
        return ""
    s = s.replace("\r\n", "\n").strip()
    # 移除孤立 UTF-16 代理字符，避免 iOS JSON 解析异常
    return "".join(ch for ch in s if not (0xD800 <= ord(ch) <= 0xDFFF))


def infer_category(title: str, prompt: str, raw_cat: str = "") -> str:
    text = f"{raw_cat} {title} {prompt[:160]}".lower()
    rules = [
        ("人像写真", ["portrait", "人像", "写真", "肖像", "自拍", "证件照", "女孩", "女生", "女子", "少女", "男性", "人物", "情侣", "头像", "profile", "avatar", "headshot", "fashion", "杂志封面"]),
        ("海报设计", ["poster", "海报", "封面", "卡片", "名片", "logo", "排版", "引言卡", "报纸", "杂志", "广告", "infographic", "信息图", "banner", "social-media"]),
        ("动漫二次元", ["anime", "动漫", "二次元", "漫画", "manga", "chibi", "q版", "日漫", "浮世绘", "鬼灭", "手办", "盲盒", "figurine"]),
        ("插画艺术", ["illustration", "插画", "水彩", "油画", "像素", "pixel", "绘本", "剪纸", "粘土", "3d", "isometric", "等距", "毛绒", "水晶", "艺术"]),
        ("产品电商", ["product", "产品", "电商", "美食", "饮料", "咖啡", "香水", "包装", "商业", "food", "bottle", "sneaker", "球鞋", "静物"]),
        ("修图编辑", ["edit", "修图", "换装", "修复", "老照片", "restore", "上色", "去除", "替换", "inpaint", "retouch", "年龄"]),
        ("建筑空间", ["architecture", "建筑", "室内", "房间", "城市", "咖啡馆", "客厅", "interior", "building", "cityscape"]),
        ("车辆机械", ["car", "vehicle", "汽车", "跑车", "机甲", "摩托", "飞机", "机械", "mecha"]),
        ("自然风景", ["landscape", "风景", "山水", "森林", "海滩", "日落", "星空", "山峰", "nature", "scenery"]),
        ("游戏", ["game", "游戏", "ui", "角色设定", "立绘", "rpg", "道具图标", "技能图标"]),
        ("随手拍", ["snapshot", "随手拍", "街拍", "胶片", "拍立得", "polaroid", "candid", "street photo"]),
    ]
    for cat, kws in rules:
        if any(k in text for k in kws):
            return cat
    return "其他"


def parse_songguoxs() -> tuple[list[dict], dict[str, str]]:
    raw = fetch_text("https://raw.githubusercontent.com/songguoxs/gpt4o-image-prompts/HEAD/data/prompts.json")
    data = json.loads(raw)
    items_out: list[dict] = []
    prompts_map: dict[str, str] = {}
    base_img = "https://raw.githubusercontent.com/songguoxs/gpt4o-image-prompts/HEAD/"

    for row in data.get("items", []):
        rid = str(row.get("id", "")).strip()
        title = clean_text(str(row.get("title", "")))
        imgs = row.get("images") or []
        prompts = row.get("prompts") or []
        prompt = clean_text("\n\n".join(str(p).strip() for p in prompts if str(p).strip()))
        if not rid or not imgs or not prompt:
            continue
        img_path = str(imgs[0]).strip()
        img_url = img_path if img_path.startswith("http") else (base_img + img_path.lstrip("/"))
        model = clean_text(str(row.get("model") or "GPT-4o / Nano Banana"))
        cat = infer_category(title, prompt)
        work_id = f"sg-{rid}"
        prompts_map[work_id] = prompt
        items_out.append({
            "id": work_id,
            "title": title or f"Songguoxs #{rid}",
            "category": cat,
            "subcategory": "Songguoxs",
            "image": img_url,
            "thumb": img_url,
            "model": model,
            "sourceKey": "songguoxs",
            "sourceName": "Songguoxs",
            "excerpt": prompt[:90],
            "promptLen": len(prompt),
        })
    return items_out, prompts_map


def parse_picotrex() -> tuple[list[dict], dict[str, str]]:
    md = fetch_text("https://raw.githubusercontent.com/PicoTrex/Awesome-Nano-Banana-images/HEAD/README.md")
    base_img = "https://raw.githubusercontent.com/PicoTrex/Awesome-Nano-Banana-images/HEAD/"
    sections = re.split(r"(?m)^###\s+", md)[1:]
    items_out: list[dict] = []
    prompts_map: dict[str, str] = {}
    seen_ids: set[str] = set()

    for idx, sec in enumerate(sections, start=1):
        lines = sec.splitlines()
        if not lines:
            continue
        header = lines[0].strip()
        # 提取干净标题，去掉 markdown 链接与作者尾巴
        title = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", header)
        title = re.sub(r"^例\s*\d+\s*[:：]\s*", "", title)
        title = re.sub(r"[（(]by\s+[^）)]+[）)]", "", title, flags=re.IGNORECASE).strip()
        title = clean_text(title)
        if not title:
            continue

        # 找所有图片（优先 output 图）
        img_matches = re.findall(r'<img[^>]+src="([^"]+)"', sec)
        if not img_matches:
            img_matches = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", sec)
        img_matches = [u.strip() for u in img_matches if not u.strip().startswith("https://img.shields.io")]
        if not img_matches:
            continue
        chosen_img = next((u for u in img_matches if "output" in u.lower()), img_matches[-1])
        img_url = chosen_img if chosen_img.startswith("http") else (base_img + chosen_img.lstrip("./"))

        # 找代码块提示词
        code_blocks = re.findall(r"```[a-zA-Z0-9_-]*\n(.*?)```", sec, flags=re.DOTALL)
        prompt = clean_text("\n\n".join(b.strip() for b in code_blocks if len(b.strip()) > 12))
        if not prompt:
            continue

        work_id = f"pt-{idx}"
        if work_id in seen_ids:
            continue
        seen_ids.add(work_id)

        cat = infer_category(title, prompt)
        prompts_map[work_id] = prompt
        items_out.append({
            "id": work_id,
            "title": title,
            "category": cat,
            "subcategory": "PicoTrex",
            "image": img_url,
            "thumb": img_url,
            "model": "Nano Banana Pro",
            "sourceKey": "picotrex",
            "sourceName": "PicoTrex",
            "excerpt": prompt[:90],
            "promptLen": len(prompt),
        })
    return items_out, prompts_map


def parse_youmind() -> tuple[list[dict], dict[str, str]]:
    md = fetch_text("https://raw.githubusercontent.com/YouMind-OpenLab/awesome-nano-banana-pro-prompts/HEAD/README_zh.md")
    sections = re.split(r"(?m)^###\s+No\.\s*(\d+)\s*[:：]\s*", md)
    items_out: list[dict] = []
    prompts_map: dict[str, str] = {}
    seen_ids: set[str] = set()

    # sections 形如 [prefix, num1, body1, num2, body2, ...]
    for i in range(1, len(sections) - 1, 2):
        num = sections[i].strip()
        body = sections[i + 1]
        lines = body.splitlines()
        if not lines:
            continue
        title = clean_text(lines[0].strip())
        code_blocks = re.findall(r"```[a-zA-Z0-9_-]*\n(.*?)```", body, flags=re.DOTALL)
        prompt = clean_text("\n\n".join(b.strip() for b in code_blocks if len(b.strip()) > 12))
        img_matches = re.findall(r'<img[^>]+src="(https?://[^"]+)"', body)
        img_matches = [u.strip() for u in img_matches if "shields.io" not in u and "badge" not in u.lower()]
        if not title or not prompt or not img_matches:
            continue

        work_id = f"ym-{num}"
        if work_id in seen_ids:
            continue
        seen_ids.add(work_id)

        img_url = img_matches[0]
        cat = infer_category(title, prompt)
        prompts_map[work_id] = prompt
        items_out.append({
            "id": work_id,
            "title": title,
            "category": cat,
            "subcategory": "YouMind",
            "image": img_url,
            "thumb": img_url,
            "model": "Nano Banana Pro",
            "sourceKey": "youmind",
            "sourceName": "YouMind",
            "excerpt": prompt[:90],
            "promptLen": len(prompt),
        })
    return items_out, prompts_map


def parse_gpt_image2() -> tuple[list[dict], dict[str, str]]:
    raw = fetch_text("https://raw.githubusercontent.com/jqy-yo/awesome-gpt-image-2-prompts/HEAD/data/prompts.jsonl")
    items_out: list[dict] = []
    prompts_map: dict[str, str] = {}

    for idx, line in enumerate(raw.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        slug = str(row.get("slug") or idx).strip()
        title = clean_text(str(row.get("title") or slug))
        prompt = clean_text(str(row.get("prompt_text") or ""))
        img_url = str(row.get("cover_image_url") or "").strip()
        if not img_url:
            ex = row.get("example_image_urls") or []
            if ex:
                img_url = str(ex[0]).strip()
        if not prompt or not img_url.startswith("http"):
            continue

        raw_cat = str(row.get("category") or "")
        model = clean_text(str(row.get("model_hint") or "GPT-Image-1"))
        cat = infer_category(title, prompt, raw_cat)
        work_id = f"gi2-{idx}"
        prompts_map[work_id] = prompt
        items_out.append({
            "id": work_id,
            "title": title,
            "category": cat,
            "subcategory": "GPT-Image2",
            "image": img_url,
            "thumb": img_url,
            "model": model,
            "sourceKey": "gptimage2",
            "sourceName": "GPT-Image2",
            "excerpt": prompt[:90],
            "promptLen": len(prompt),
        })
    return items_out, prompts_map


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")

    # 读取已有缓存作为某个上游偶发失败时的容错兜底
    prev_items_by_source: dict[str, list[dict]] = {}
    catalog_path = DOCS / "catalog.json"
    if catalog_path.is_file():
        try:
            old = json.loads(catalog_path.read_text(encoding="utf-8"))
            for it in old.get("items", []):
                prev_items_by_source.setdefault(it.get("sourceKey", ""), []).append(it)
        except Exception:
            pass

    collectors = [
        ("picotrex", "PicoTrex", "https://github.com/PicoTrex/Awesome-Nano-Banana-images", parse_picotrex),
        ("youmind", "YouMind", "https://github.com/YouMind-OpenLab/awesome-nano-banana-pro-prompts", parse_youmind),
        ("songguoxs", "Songguoxs", "https://github.com/songguoxs/gpt4o-image-prompts", parse_songguoxs),
        ("gptimage2", "GPT-Image2", "https://github.com/jqy-yo/awesome-gpt-image-2-prompts", parse_gpt_image2),
    ]

    all_items: list[dict] = []
    sources_meta: list[dict] = []

    for key, name, repo_url, fn in collectors:
        try:
            items, pmap = fn()
            if not items:
                raise RuntimeError("empty result")
            shard_path = PROMPTS_DIR / f"{key}.json"
            shard_path.write_text(json.dumps(pmap, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            all_items.extend(items)
            sources_meta.append({"key": key, "name": name, "repo": repo_url, "count": len(items), "status": "ok"})
            print(f"OK  {key:10s}: {len(items)} items")
        except Exception as exc:
            fallback = prev_items_by_source.get(key, [])
            all_items.extend(fallback)
            sources_meta.append({"key": key, "name": name, "repo": repo_url, "count": len(fallback), "status": f"fallback: {exc}"})
            print(f"WARN {key:10s}: failed ({exc}), kept {len(fallback)} cached items", file=sys.stderr)

    catalog = {
        "schemaVersion": 1,
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total": len(all_items),
        "sources": sources_meta,
        "items": all_items,
    }
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"TOTAL_EXTRA_ITEMS: {len(all_items)}")


if __name__ == "__main__":
    main()
