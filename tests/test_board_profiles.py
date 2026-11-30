# pyright: reportMissingImports=false
import argparse
import sys
import unittest
from pathlib import Path
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

import board
import main


class BoardProfileTests(unittest.TestCase):
    def setUp(self):
        print_patcher = patch("builtins.print")
        print_patcher.start()
        self.addCleanup(print_patcher.stop)

    def test_board_details_shows_profile_policy(self):
        policy = "Board: launch-board\nPolicy: restricted\nConfigured profiles: lead, security"
        outputs = iter(
            [
                ("", 0),
                ("Current board: launch-board", 0),
                (policy, 0),
            ]
        )

        with (
            patch.object(board, "run", side_effect=lambda *args, **kwargs: next(outputs)) as run,
            patch("builtins.print") as print_mock,
        ):
            self.assertEqual(board.board_details("launch-board"), "launch-board")

        self.assertEqual(
            run.call_args_list,
            [
                call(["hermes", "kanban", "boards", "switch", "launch-board"], check=False),
                call(["hermes", "kanban", "boards", "show"], check=False),
                call(["hermes", "kanban", "profiles", "show"], check=False),
            ],
        )
        print_mock.assert_any_call(policy)

    def test_blank_profiles_leave_the_board_unrestricted(self):
        with patch.object(board, "run") as run:
            board.set_board_profiles(None)
            board.set_board_profiles(["", "  "])

        run.assert_not_called()

    def test_none_creates_an_empty_allowlist(self):
        with patch.object(board, "run") as run:
            board.set_board_profiles(["none"])

        run.assert_called_once_with(
            ["hermes", "kanban", "profiles", "set", "--none"],
            capture=False,
        )

    def test_none_cannot_be_combined_with_profile_names(self):
        with patch.object(board, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "cannot be combined"):
                board.set_board_profiles(["none", "lead"])

        run.assert_not_called()

    def test_board_parser_accepts_repeatable_profiles(self):
        try:
            args = main.build_parser().parse_args(
                [
                    "board",
                    "Launch Board",
                    "/tmp/launch",
                    "--profiles",
                    "lead,security",
                    "--profiles",
                    "reviewer",
                ]
            )
        except SystemExit as exc:
            self.fail(f"parser rejected --profiles: {exc}")

        self.assertEqual(args.profiles, ["lead,security", "reviewer"])

    def test_creation_sets_requested_profiles(self):
        args = argparse.Namespace(
            name="Launch Board",
            workspace="/tmp/launch",
            profiles=["lead,security", "reviewer"],
        )
        commands = []

        def fake_run(cmd, **kwargs):
            commands.append(cmd)
            return "", 0

        with (
            patch.object(board, "fetch_boards", return_value=[]),
            patch.object(board, "run", side_effect=fake_run),
            patch.object(board, "board_details", return_value="launch-board"),
            patch("builtins.input", return_value="b"),
        ):
            board.cmd_board(args)

        self.assertIn(
            [
                "hermes",
                "kanban",
                "boards",
                "create",
                "launch-board",
                "--name",
                "Launch Board",
                "--default-workdir",
                "/tmp/launch",
                "--switch",
            ],
            commands,
        )
        self.assertIn(
            ["hermes", "kanban", "profiles", "set", "lead", "security", "reviewer"],
            commands,
        )

    def test_existing_board_rejects_creation_only_profiles(self):
        args = argparse.Namespace(
            name="Existing Board",
            workspace="/tmp/existing",
            profiles=["lead"],
        )

        with (
            patch.object(board, "fetch_boards", return_value=[{"slug": "existing-board"}]),
            patch.object(board, "run") as run,
            patch.object(board, "board_details", return_value="existing-board"),
            patch("builtins.input", return_value="b"),
        ):
            with self.assertRaisesRegex(RuntimeError, "already exists"):
                board.cmd_board(args)

        run.assert_not_called()

    def test_selected_existing_board_rejects_creation_only_profiles(self):
        args = argparse.Namespace(name=None, workspace=None, profiles=["lead"])

        with (
            patch.object(board, "fetch_boards", return_value=[{"slug": "existing-board"}]),
            patch.object(board, "select_board", return_value={"slug": "existing-board"}),
            patch.object(board, "run") as run,
            patch.object(board, "board_details", return_value="existing-board"),
            patch("builtins.input", return_value="b"),
        ):
            with self.assertRaisesRegex(RuntimeError, "already exists"):
                board.cmd_board(args)

        run.assert_not_called()

    def test_interactive_creation_prompts_for_profiles(self):
        args = argparse.Namespace(name=None, workspace=None, profiles=None)
        commands = []

        def fake_run(cmd, **kwargs):
            commands.append(cmd)
            return "", 0

        with (
            patch.object(board, "fetch_boards", return_value=[{"slug": "existing"}]),
            patch.object(board, "select_board", return_value="__create__"),
            patch.object(board, "run", side_effect=fake_run),
            patch.object(board, "board_details", return_value="new-board"),
            patch(
                "builtins.input",
                side_effect=["New Board", "", "lead, security", "b"],
            ),
        ):
            board.cmd_board(args)

        self.assertIn(
            ["hermes", "kanban", "profiles", "set", "lead", "security"],
            commands,
        )


if __name__ == "__main__":
    unittest.main()
