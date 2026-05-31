"""产品数据种子脚本 — 读取 data/products/phones.json

写入 ChromaDB（产品规格/可检索内容）+ Redis（价格 + ID 映射）+ 重建 BM25。

用法:
    python scripts/seed_products.py

前置条件:
    ChromaDB 和 Redis 已启动 (docker-compose up -d chromadb redis)
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.memory.chroma_client import get_chroma
from app.memory.redis_client import get_redis
from app.memory.bm25_index import rebuild_bm25
from app.logger import log


def _build_content(p: dict) -> str:
    """将结构化产品数据拼接为搜索友好的文本段落。"""
    s = p["specs"]
    storage_str = " / ".join(so["size"] for so in s["storage_options"])
    color_str = "、".join(s["colors"])
    price = p["pricing"]["current_price"]

    parts = [
        f"{p['name']}（产品编号 {p['product_id']}）是 {p['brand']} 的{p['category']}产品。",
        f"搭载 {s['processor']}，配备 {s['display']}。",
        f"后置摄像头：{s['rear_camera']}。",
        f"前置摄像头：{s['front_camera']}。",
        f"电池 {s['battery']}。",
        f"运行 {s['os']} 系统。",
        f"重量 {s['weight_g']}g，尺寸 {s['dimensions']}。",
        f"颜色可选：{color_str}。",
        f"存储配置：{storage_str}。",
        f"当前售价 ¥{price:,}。",
    ]
    return "".join(parts)


def seed():
    phones_path = Path(__file__).parent.parent / "data" / "products" / "phones.json"
    with open(phones_path, encoding="utf-8") as f:
        products = json.load(f)
    print(f"读取 {len(products)} 款手机数据")

    chroma = get_chroma()
    redis = get_redis()

    added = 0
    skipped = 0

    for p in products:
        doc_id = p["doc_id"]
        product_id = p["product_id"]

        # ── ChromaDB ──
        existing = chroma.knowledge.get(ids=[doc_id])
        if existing and existing["ids"]:
            skipped += 1
        else:
            content = _build_content(p)
            chroma.knowledge.add(
                documents=[content],
                metadatas=[{
                    "category": "product",
                    "product_id": product_id,
                    "brand": p["brand"],
                    "product_name": p["name"],
                    "tags": ",".join(p["tags"]),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }],
                ids=[doc_id],
            )
            added += 1

        # ── Redis 价格 ──
        pricing = p["pricing"]
        redis.set_product_price(product_id, pricing)

        # ── Redis ID 映射 ──
        redis.set_product_doc_id(product_id, doc_id)

        print(f"  [+] {product_id} {p['name']}")

    print(f"\nChromaDB: 新增 {added}, 跳过 {skipped}")
    print(f"Redis: 已写入 {len(products)} 组价格 + ID 映射")

    # ── 重建 BM25 ──
    print("\n重建 BM25 索引...")
    rebuild_bm25()
    print("BM25 索引重建完成")
    print("\n产品数据种子完毕")


if __name__ == "__main__":
    seed()
