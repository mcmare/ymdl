# Публикация на PyPI

Имя дистрибутива и основная команда: `dlym`. Импорт: `ymd`. Старая команда `yandex-music-downloader` сохранена для совместимости.

## Первичная настройка

В аккаунте PyPI откройте [Publishing](https://pypi.org/manage/account/publishing/)
и добавьте GitHub Trusted Publisher (Pending Publisher для нового проекта):

| Поле | Значение |
|---|---|
| PyPI Project Name | `dlym` |
| Owner | `mcmare` |
| Repository name | `ymdl` |
| Workflow name | `publish.yml` |
| Environment name | `pypi` |

GitHub Actions использует OIDC: создавать токены PyPI и добавлять их в Secrets не нужно.
Подробнее: [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).

## Выпуск

1. Установите новую версию в `pyproject.toml` и отправьте изменение в `main`.
2. Создайте GitHub Release с тегом `v<версия>`, совпадающим с версией пакета.
   Для публикации без GitHub Release можно запустить workflow вручную из ветки `main`
   либо отправить в `main` коммит с маркером `[publish pypi]` в сообщении.
   Обычные коммиты без маркера запускают только проверки, без публикации.
3. Workflow собирает wheel и sdist, проверяет метаданные, установку, CLI и регрессионные тесты на нескольких версиях Python,
   затем публикует пакет только при успешном завершении проверок.

Каждая версия на PyPI неизменяема: для повторного выпуска нужно увеличить версию.

Проверка:

```sh
python -m pip install -U dlym
dlym --help
```
