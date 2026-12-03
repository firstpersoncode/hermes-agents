# pyright: reportMissingImports=false
import argparse
import sys
import unittest
from unittest import mock
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

import board
import common
import status
import tasks


class ChatSkillsTests(unittest.TestCase):
    def test_chat_command_omits_skills_when_none_enabled(self):
        with (
            patch.object(common, "discover_local_skills", return_value=[]),
            patch.object(common, "get_disabled_skills", return_value=set()),
        ):
            self.assertEqual(
                common.hermes_chat_command("lead"),
                ["hermes", "-p", "lead", "chat", "--cli"],
            )

    def test_profile_chat_preloads_enabled_local_skills(self):
        with (
            patch.object(status, "run", return_value=("", 0)),
            patch.object(status, "discover_local_skills", return_value=["alpha", "beta", "gamma"]),
            patch.object(status, "get_disabled_skills", return_value={"beta"}),
            patch.object(common, "discover_local_skills", return_value=["alpha", "beta", "gamma"]),
            patch.object(common, "get_disabled_skills", return_value={"beta"}),
            patch.object(status, "current_board_slug", return_value="board"),
            patch.object(status, "fetch_tasks", return_value=[]),
            patch("builtins.input", side_effect=["1", "", "0"]),
            patch.object(status.os, "execvpe") as execvpe,
            patch("builtins.print"),
        ):
            status.profile_details("lead")

        template_path = Path(__file__).resolve().parents[1] / "lib" / "initial_prompt_template.txt"
        expected_prompt = template_path.read_text().replace("{profile-name}", "lead").replace("{profile-description}", "").replace("{skills}", "- alpha\n- gamma")
        execvpe.assert_called_once_with(
            "hermes",
            ["hermes", "-p", "lead", "chat", "--cli", "--skills", "alpha,gamma", "-q", expected_prompt],
            mock.ANY,
        )

    def test_profile_chat_with_initial_prompt(self):
        with (
            patch.object(status, "run", return_value=("", 0)),
            patch.object(status, "discover_local_skills", return_value=["alpha", "beta", "gamma"]),
            patch.object(status, "get_disabled_skills", return_value={"beta"}),
            patch.object(common, "discover_local_skills", return_value=["alpha", "beta", "gamma"]),
            patch.object(common, "get_disabled_skills", return_value={"beta"}),
            patch.object(status, "current_board_slug", return_value="board"),
            patch.object(status, "fetch_tasks", return_value=[]),
            patch("builtins.input", side_effect=["1", "Hello there", "0"]),
            patch.object(status.os, "execvpe") as execvpe,
            patch("builtins.print"),
        ):
            status.profile_details("lead")

        execvpe.assert_called_once_with(
            "hermes",
            ["hermes", "-p", "lead", "chat", "--cli", "--skills", "alpha,gamma", "-q", "Hello there"],
            mock.ANY,
        )

    def test_task_chat_preloads_enabled_local_skills(self):
        task = {
            "id": "task-1",
            "title": "Implement feature",
            "body": "Task body",
            "workspace_path": "/tmp/project",
            "assignee": "lead",
        }
        query = (
            "Task: Implement feature. Body: Task body. "
            "Workspace: /tmp/project. What are you working on and what is the status?"
        )
        with (
            patch.object(board, "ensure_board", return_value="board"),
            patch.object(tasks, "fetch_tasks", return_value=[task]),
            patch.object(tasks, "select_task", return_value=task),
            patch.object(tasks, "show_task_details", return_value=task),
            patch.object(common, "discover_local_skills", return_value=["alpha", "beta"]),
            patch.object(common, "get_disabled_skills", return_value={"beta"}),
            patch("builtins.input", return_value="o"),
            patch.object(tasks.os, "execvpe", side_effect=RuntimeError("stop")) as execvpe,
            patch("builtins.print"),
        ):
            with self.assertRaisesRegex(RuntimeError, "stop"):
                tasks.cmd_tasks(argparse.Namespace(board="board", status=None))

        execvpe.assert_called_once_with(
            "hermes",
            ["hermes", "-p", "lead", "chat", "--cli", "--skills", "alpha", "-q", query],
            mock.ANY,
        )


if __name__ == "__main__":
    unittest.main()
