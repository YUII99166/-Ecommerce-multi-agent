"""RAG 知识库数据导入脚本

从 data/rag_knowledge/*.json 读取数据并写入 ChromaDB。

用法:
    python -m data.ingest_knowledge
"""

import json
from pathlib import Path

from app.memory.rag import get_rag
from app.memory.redis_client import get_redis
from app.logger import log


DATA_DIR = Path(__file__).parent / "rag_knowledge"


def load_and_ingest():
    rag = get_rag()

    # 清空已有知识库（可选）
    current_count = rag.count()
    log.info("当前知识库文档数: %s", current_count)

    total_imported = 0
    total_skipped = 0

    for json_file in sorted(DATA_DIR.glob("*.json")):
        with open(json_file, encoding="utf-8") as f:
            docs = json.load(f)

        for doc in docs:
            doc_id = doc["doc_id"]

            # 检查是否已存在
            try:
                existing = rag._chroma.knowledge.get(ids=[doc_id])
                if existing and existing["ids"]:
                    total_skipped += 1
                    continue
            except Exception:
                pass

            rag.add_document(
                doc_id=doc_id,
                content=doc["content"],
                category=doc["category"],
                tags=doc.get("tags", []),
                title=doc.get("title", ""),
            )
            total_imported += 1

        log.info("  %s: %d 条", json_file.name, len(docs))

    new_count = rag.count()
    log.info("导入完成: 新增 %d, 跳过 %d (已存在)", total_imported, total_skipped)
    log.info("知识库总文档数: %d → %d", current_count, new_count)

    # 验证搜索
    print("\n=== 检索验证 ===")
    test_queries = [
        ("退货政策", "policy"),
        ("iPhone 15 Pro", "product"),
        ("怎么退货", "faq"),
        ("618 活动", "promotion"),
        ("笔记本选购", "product"),
    ]
    for query, category in test_queries:
        results = rag.search(query, top_k=2, category=category)
        print(f"\n查询: [{category}] {query}")
        for r in results:
            content = r["content"][:80]
            print(f"  [{r['score']:.4f}] {content}...")

    return total_imported


if __name__ == "__main__":
    load_and_ingest()
