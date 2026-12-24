import sys

# Legacy token helpers remain available here for existing Python callers.
from ymd.auth import (
    TOKEN_FILE_ERROR,
    UNAUTHORIZED_MESSAGE,
    read_token,
    resolve_token,
    save_token,
    token_path,
)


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
            if args.show_token:
                print(token.access_token)
        else:
            client = Client(resolve_token(args.token))
        if args.search is not None:
            print_tracks(client, args.search.strip(), (args.page or 1) - 1)
    except UnauthorizedError:
        print(UNAUTHORIZED_MESSAGE, file=sys.stderr)
        return 1
    except YandexMusicError:
        print("Запрос к Яндекс Музыке не выполнен.", file=sys.stderr)
        return 1
    except (OSError, UnicodeError):
        print(TOKEN_FILE_ERROR, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0
