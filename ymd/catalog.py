import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


def token_path():
    config_dir = os.getenv("LOCALAPPDATA") or os.getenv("XDG_CONFIG_HOME")
    config_home = Path(config_dir) if config_dir else Path.home() / ".config"
    return config_home / "yandex-music-downloader" / "catalog.token"


def read_token():
    try:
        return token_path().read_text(encoding="utf-8").strip() or None
    except FileNotFoundError:
        return None


def save_token(token):
    path = token_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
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


def show_device_code(code):
    print(f"Откройте {code.verification_url}", file=sys.stderr)
    print(f"Введите код {code.user_code}", file=sys.stderr, flush=True)


def print_tracks(client, query, page):
    result = client.search(query, type_="track", page=page)
    tracks = result.tracks.results if result and result.tracks else []
    if not tracks:
        print("Треки не найдены.", file=sys.stderr)
        return

    for track in tracks:
        artists = ", ".join(artist.name for artist in track.artists or [] if artist.name)
        name = f"{artists} — {track.title}" if artists else track.title
        url = f"https://music.yandex.ru/track/{track.id}"
        if track.albums and track.albums[0].id is not None:
            url = f"https://music.yandex.ru/album/{track.albums[0].id}/track/{track.id}"
        print(f"{track.id}\t{name}\t{url}")


def run(args):
    from yandex_music import Client
    from yandex_music.exceptions import UnauthorizedError, YandexMusicError

    try:
        if args.login:
            client = Client()
            token = client.device_auth(on_code=show_device_code)
            save_token(token.access_token)
            print("Авторизация сохранена.", file=sys.stderr)
            if args.search is None or args.show_token:
                print(token.access_token)
        else:
            client = Client(args.token or os.getenv("YANDEX_MUSIC_TOKEN") or read_token())
        if args.search is not None:
            print_tracks(client, args.search.strip(), (args.page or 1) - 1)
    except UnauthorizedError:
        print("Яндекс Музыка отклонила токен. Выполните --login.", file=sys.stderr)
        return 1
    except YandexMusicError:
        print("Запрос к Яндекс Музыке не выполнен.", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Ошибка доступа к файлу авторизации: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0
