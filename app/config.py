from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,  # 空字符串不覆盖默认值
    )

    @field_validator("llm_base_url", mode="before")
    @classmethod
    def strip_url(cls, v):
        if isinstance(v, str):
            return v.strip()
        return v

    # ─── LLM ───
    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o"
    llm_base_url: str = ""
    llm_temperature: float = 0.7

    # ─── Redis ───
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str = ""

    # ─── Embedding ───
    embedding_model: str = "text-embedding-3-small"
    embedding_base_url: str = ""
    embedding_api_key: str = ""

    # ─── Re-ranker ───
    # siliconflow（推荐） / dashscope / local
    reranker_provider: str = "local"
    rerank_min_score: float = 0.3
    siliconflow_api_key: str = ""
    dashscope_api_key: str = ""

    # ─── Hybrid Search ───
    hybrid_vector_weight: float = 0.7
    hybrid_bm25_weight: float = 0.3

    # ─── ChromaDB ───
    chroma_persist_path: str = "./chroma_data"
    chroma_collection: str = "ecommerce_memory"

    # ─── JWT ───
    jwt_secret_key: str = "change-this-to-a-random-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24

    # ─── 数字人 Duix.Avatar ───
    duix_base_url: str = "http://localhost:18180"
    duix_output_dir: str = "./static/videos"
    duix_avatar_id: str = "female01"
    duix_language: str = "zh-CN"

    # ─── 服务 ───
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_debug: bool = True
    log_level: str = "INFO"

    # ─── 智谱 AI (GLM-ASR / GLM-TTS / Embedding) ───
    zhipuai_api_key: str = ""

    # ─── Phase 管控 ───
    current_phase: str = "phase2"

    @property
    def redis_url(self) -> str:
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
