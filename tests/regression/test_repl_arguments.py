"""Check values the interactive client actually sends to the SDK."""
import importlib.util
import io
from pathlib import Path
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[2] / "tools" / "cli" / "obelisk_cli.py"
spec = importlib.util.spec_from_file_location("obelisk_cli", path)
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


class ReplArguments(unittest.TestCase):
    def run_lines(self, lines):
        output = io.StringIO()
        with patch.object(cli, "ObeliskClient") as client, \
                patch("builtins.input", side_effect=lines + ["exit"]), \
                patch("sys.stdout", output):
            self.assertEqual(cli.run_repl("127.0.0.1", 7379), 0)
            return client.return_value.execute_command.call_args_list, output.getvalue()

    def test_quoted_keys_and_values_are_single_arguments(self):
        calls, _ = self.run_lines(['SET "first name" "Ada  Lovelace"', "GET 'first name'"])
        self.assertEqual([c.args for c in calls], [
            ("SET", "first name", "Ada  Lovelace"), ("GET", "first name"),
        ])

    def test_bad_quote_does_not_send_any_command_or_end_session(self):
        calls, output = self.run_lines(['SET name "unfinished', "PING"])
        self.assertEqual([c.args for c in calls], [("PING",)])
        self.assertIn("Invalid command arguments", output)


if __name__ == "__main__":
    unittest.main()
