import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # 阿里云函数计算配置
    FC_DEBUG: bool = os.getenv("FC_DEBUG", "true").lower() == "true"

    # AI 模型配置（兼容 OpenAI 和 DashScope）
    AI_API_KEY: str = os.getenv("AI_API_KEY", "")
    AI_BASE_URL: str = os.getenv("AI_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    AI_MODEL: str = os.getenv("AI_MODEL", "qwen-plus")

    # Redis 配置（可选）
    REDIS_HOST: str = os.getenv("REDIS_HOST", "")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    REDIS_TTL: int = 3600  # 缓存有效期 1 小时
    REDIS_ENABLED: bool = os.getenv("REDIS_ENABLED", "false").lower() == "true"

    # 文件上传限制
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB


settings = Settings()
