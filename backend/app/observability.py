import os
from langfuse import get_client
from langfuse.langchain import CallbackHandler
from app.config import settings


def _sync_langfuse_env() -> bool:
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        return False
    os.environ.setdefault("LANGFUSE_PUBLIC_KEY", settings.langfuse_public_key)
    os.environ.setdefault("LANGFUSE_SECRET_KEY", settings.langfuse_secret_key)
    if settings.langfuse_host:
        os.environ.setdefault("LANGFUSE_HOST", settings.langfuse_host)
        os.environ.setdefault("LANGFUSE_BASE_URL", settings.langfuse_host)
    return True


def build_langfuse_handler():
    if not _sync_langfuse_env():
        return None
    try:
        return CallbackHandler()
    except Exception:
        return None


def flush_langfuse() -> None:
    if not _sync_langfuse_env():
        return 
    try:
        get_client().flush()
    except Exception:
        pass