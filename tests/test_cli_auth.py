import contextlib
import io
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from yandex_music.exceptions import UnauthorizedError
from ymd import catalog, cli


class CliAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env = patch.dict(os.environ, {"XDG_CONFIG_HOME": self.temp.name, "LOCALAPPDATA": ""})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("YANDEX_MUSIC_TOKEN", None)

    def invoke(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch("sys.argv", ["dlym", *args]), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                code = cli.main()
            except SystemExit as exc:
                code = exc.code
        return code or 0, stdout.getvalue(), stderr.getvalue()

    def download_token(self, *args):
        # The real CLI chooses credentials, but no network or audio access occurs.
        with patch("ymd.core.init_client", autospec=True) as init_client:
            init_client.return_value.tracks.return_value = []
            result = self.invoke("--track-id", "123", *args)
            self.assertEqual(result[0], 0, result[2])
            return init_client.call_args.kwargs["token"]

    def test_download_reuses_previous_login_cache(self):
        catalog.save_token("saved-test-token")
        self.assertEqual(self.download_token(), "saved-test-token")

    def test_download_prefers_environment_to_cache(self):
        catalog.save_token("saved-test-token")
        os.environ["YANDEX_MUSIC_TOKEN"] = "env-test-token"
        self.assertEqual(self.download_token(), "env-test-token")

    def test_explicit_download_token_has_highest_priority_without_overwriting_cache(self):
        catalog.save_token("saved-test-token")
        os.environ["YANDEX_MUSIC_TOKEN"] = "env-test-token"
        self.assertEqual(self.download_token("--token", "explicit-test-token"), "explicit-test-token")
        self.assertEqual(catalog.read_token(), "saved-test-token")

    def test_login_saves_token_privately_and_does_not_expose_it_by_default(self):
        with patch("yandex_music.Client", autospec=True) as client:
            client.return_value.device_auth.return_value = SimpleNamespace(access_token="fake-oauth-secret")
            code, out, err = self.invoke("login")
        self.assertEqual(code, 0)
        self.assertEqual(catalog.read_token(), "fake-oauth-secret")
        path = Path(self.temp.name) / "yandex-music-downloader" / "catalog.token"
        self.assertEqual(path.read_text().strip(), "fake-oauth-secret")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertNotIn("fake-oauth-secret", out + err)
        self.assertEqual(self.download_token(), "fake-oauth-secret")

    def test_explicit_show_token_preserves_script_usage(self):
        with patch("yandex_music.Client", autospec=True) as client:
            client.return_value.device_auth.return_value = SimpleNamespace(access_token="fake-oauth-secret")
            code, out, err = self.invoke("--login", "--show-token")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), "fake-oauth-secret")
        self.assertEqual(catalog.read_token(), "fake-oauth-secret")

    def test_search_reuses_cache(self):
        catalog.save_token("cached-search-token")
        with patch("yandex_music.Client", autospec=True) as client:
            client.return_value.search.return_value = None
            code, out, err = self.invoke("search", "synthetic example")
        self.assertEqual(code, 0, err)
        self.assertEqual(client.call_args.args[0], "cached-search-token")

    def test_login_and_search_use_new_token_without_echo(self):
        with patch("yandex_music.Client", autospec=True) as client:
            client.return_value.device_auth.return_value = SimpleNamespace(access_token="new-test-secret")
            client.return_value.search.return_value = None
            code, out, err = self.invoke("--login", "--search", "synthetic example")
        self.assertEqual(code, 0, err)
        self.assertNotIn("new-test-secret", out + err)
        self.assertEqual(catalog.read_token(), "new-test-secret")

    def test_missing_download_token_provides_login_instruction(self):
        with patch("ymd.core.init_client", autospec=True) as init_client:
            code, out, err = self.invoke("--track-id", "123")
        self.assertEqual(code, 2)
        self.assertIn("dlym login", err)
        init_client.assert_not_called()

    def test_rejected_cached_token_has_actionable_error_and_no_secret(self):
        catalog.save_token("expired-test-secret")
        with patch("ymd.core.init_client", autospec=True, side_effect=UnauthorizedError("expired-test-secret")):
            try:
                code, out, err = self.invoke("--track-id", "123")
            except UnauthorizedError:
                self.fail("UnauthorizedError escaped the CLI")
        self.assertEqual(code, 1)
        self.assertIn("dlym login", err)
        self.assertNotIn("expired-test-secret", out + err)
        self.assertEqual(catalog.read_token(), "expired-test-secret")

    def test_unauthorized_during_operation_is_handled(self):
        with patch("ymd.core.init_client", autospec=True) as init_client:
            init_client.return_value.tracks.side_effect = UnauthorizedError("private-test-token")
            try:
                code, out, err = self.invoke("--track-id", "123", "--token", "private-test-token")
            except UnauthorizedError:
                self.fail("UnauthorizedError escaped the CLI")
        self.assertEqual(code, 1)
        self.assertIn("dlym login", err)
        self.assertNotIn("private-test-token", out + err)

    def test_unreadable_token_file_reports_error(self):
        # A directory at the expected file path produces a real filesystem error.
        catalog.token_path().mkdir(parents=True)
        with patch("ymd.core.init_client", autospec=True) as init_client:
            code, out, err = self.invoke("--track-id", "123")
        self.assertEqual(code, 1)
        self.assertIn("авторизац", err.lower())
        init_client.assert_not_called()

    def test_logout_removes_only_local_token(self):
        catalog.save_token("saved-test-token")
        os.environ["YANDEX_MUSIC_TOKEN"] = "env-test-token"
        code, out, err = self.invoke("logout")
        self.assertEqual(code, 0, err)
        self.assertIsNone(catalog.read_token())
        self.assertEqual(os.environ["YANDEX_MUSIC_TOKEN"], "env-test-token")

    def test_logout_when_not_logged_in_is_idempotent(self):
        code, out, err = self.invoke("--logout")
        self.assertEqual(code, 0, err)
        self.assertIsNone(catalog.read_token())

    def test_logout_rejects_download_options_without_erasing_token(self):
        catalog.save_token("saved-test-token")
        with patch("ymd.core.init_client", autospec=True) as init_client:
            code, out, err = self.invoke("logout", "--track-id", "123")
        self.assertEqual(code, 2)
        self.assertEqual(catalog.read_token(), "saved-test-token")
        init_client.assert_not_called()

    def test_environment_token_does_not_read_broken_cache(self):
        catalog.token_path().mkdir(parents=True)
        os.environ["YANDEX_MUSIC_TOKEN"] = "env-test-token"
        self.assertEqual(self.download_token(), "env-test-token")

    def test_corrupt_token_file_has_no_traceback(self):
        path = catalog.token_path()
        path.parent.mkdir(parents=True)
        path.write_bytes(b"\xff")
        with patch("ymd.core.init_client", autospec=True) as init_client:
            code, out, err = self.invoke("--track-id", "123")
        self.assertEqual(code, 1)
        self.assertIn("авторизац", err.lower())
        init_client.assert_not_called()

    def test_explicit_argv_does_not_depend_on_process_arguments(self):
        out, err = io.StringIO(), io.StringIO()
        catalog.save_token("saved-test-token")
        with patch("sys.argv", ["unrelated", "--invalid"]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["logout"])
        self.assertEqual(code, 0)
        self.assertIsNone(catalog.read_token())


if __name__ == "__main__":
    unittest.main()
