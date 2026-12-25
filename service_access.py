"""Server-side credentials. Configuration access must be explicitly requested by the operator."""

import os
from pathlib import Path
from urllib.parse import urlsplit

ORIGIN = "https://platform.memoraxai.com"


def service_key(configured=False):
    """Only read the configured platform key, never a local backend or login token."""
    if not configured:
        value = os.environ.get("MEMORAX_API_KEY", "")
    else:
        try:
            import tomllib

            path = Path.home() / ".memorax-code" / "config.toml"
            config = tomllib.loads(path.read_text(encoding="utf-8-sig"))["memorax"]
            source = urlsplit(config["endpoint"])
            if (
                source.scheme != "https"
                or source.netloc != "platform.memoraxai.com"
                or source.path.rstrip("/") not in ("", "/v1", "/v1/memories")
                or source.query
                or source.fragment
            ):
                raise ValueError("unsupported configuration")
            value = config["api_key"]
        except (ImportError, OSError, KeyError, TypeError, ValueError, AttributeError):
            raise RuntimeError("无法读取匹配官方平台的 MemoraX 设置。可改用环境变量。") from None
    if not isinstance(value, str) or not value.strip():
        raise RuntimeError("未配置 MEMORAX_API_KEY")
    value = value.strip()
    if not value.isascii() or any(ord(c) < 33 or ord(c) > 126 for c in value):
        raise RuntimeError("MemoraX 凭据格式无效")
    return value
