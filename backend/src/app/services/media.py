from app.core.config import settings


def media_url(key: str | None) -> str | None:
    if not key:
        return None
    if key.startswith("http://") or key.startswith("https://"):
        return key
    base = settings.media_base_url.rstrip("/")
    return f"{base}/{key.lstrip('/')}"


def media_key(value: str | None) -> str | None:
    if not value:
        return None
    if value.startswith("http://") or value.startswith("https://"):
        base = settings.media_base_url.rstrip("/")
        if value.startswith(base):
            return value[len(base) :].lstrip("/")
        return value
    return value.lstrip("/")
