"""知识库种子脚本 — 从 data/rag_knowledge/*.json 导入 + 重建 BM25 索引

用法:
    python scripts/seed_knowledge.py

需要先启动 ChromaDB 和 Redis:
    docker-compose up -d chromadb redis
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from data.ingest_knowledge import load_and_ingest
from app.memory.bm25_index import rebuild_bm25


def main():
    print("=" * 50)
    print("知识库种子工具")
    print("=" * 50)

    # 1) 导入知识文档
    imported = load_and_ingest()
    if imported:
        print(f"\n📥 导入 {imported} 条新文档")

    # 2) 重建 BM25 索引
    print("\n🔄 重建 BM25 索引...")
    rebuild_bm25()
    print("✅ BM25 索引重建完成")

    print("\n📋 知识库初始化完毕")


if __name__ == "__main__":
    main()
