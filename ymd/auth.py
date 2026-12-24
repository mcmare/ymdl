"""Common local OAuth token storage for all CLI operations."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Optional


TOKEN_ENV = "YANDEX_MUSIC_TOKEN"
UNAUTHORIZED_MESSAGE = (
    "Яндекс Музыка отклонила токен. Выполните dlym login. "
    "Если заданы --token или YANDEX_MUSIC_TOKEN, проверьте или уберите их."
)
TOKEN_FILE_ERROR = "Ошибка доступа к файлу авторизации. Проверьте права доступа и выполните dlym login."


def token_path() -> Path:
    # Preserve the old catalog cache so existing users do not need to log in again.
    config_dir = os.getenv("LOCALAPPDATA") or os.getenv("XDG_CONFIG_HOME")
    config_home = Path(config_dir) if config_dir else Path.home() / ".config"
    return config_home / "yandex-music-downloader" / "catalog.token"


def read_token() -> Optional[str]:
    try:
        return token_path().read_text(encoding="utf-8").strip() or None
    except FileNotFoundError:
        return None


def resolve_token(explicit_token: Optional[str] = None) -> Optional[str]:
    """Explicit CLI token > environment variable > the local OAuth cache."""
    return (
        (explicit_token or "").strip()
        or os.getenv(TOKEN_ENV, "").strip()
        or read_token()
    )


def save_token(token: str) -> None:
    path = token_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # NamedTemporaryFile creates a private file; replacement is atomic.
    temporary = NamedTemporaryFile(
        dir=path.parent, mode="w", encoding="utf-8", delete=False
    )
    temporary_path = Path(temporary.name)
    try:
        with temporary:
            temporary.write(token + "\n")
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def clear_token() -> bool:
    """Remove only the cached token, not environment credentials or the account."""
    try:
        token_path().unlink()
    except FileNotFoundError:
        return False
    return True
