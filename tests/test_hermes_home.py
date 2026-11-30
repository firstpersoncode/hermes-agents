# pyright: reportMissingImports=false
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

import common


class HermesHomeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / "hermes-dev"
        self.home.mkdir()

    def test_profile_home_uses_current_hermes_home(self):
        with patch.dict(os.environ, {"HERMES_HOME": str(self.home)}):
            self.assertEqual(common.profile_home("default"), str(self.home))
            self.assertEqual(
                common.profile_home("lead"),
                str(self.home / "profiles" / "lead"),
            )

    def test_find_hermes_python_searches_current_hermes_home(self):
        python = self.home / "installs" / "store" / "environments" / "env" / "venv" / "bin" / "python3"
        python.parent.mkdir(parents=True)
        python.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        python.chmod(0o755)

        with patch.dict(
            os.environ,
            {"HERMES_HOME": str(self.home), "PYTHONPATH": "/wrong/source"},
            clear=True,
        ):
            found, env = common.find_hermes_python()

        self.assertEqual(found, str(python))
        self.assertEqual(env, {"HERMES_HOME": str(self.home)})

    def test_discover_skills_uses_current_hermes_home(self):
        global_skill = self.home / "skills" / "global-skill"
        profile_skill = self.home / "profiles" / "lead" / "skills" / "profile-skill"
        for skill in (global_skill, profile_skill):
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("# Skill\n", encoding="utf-8")

        with patch.dict(os.environ, {"HERMES_HOME": str(self.home)}):
            self.assertEqual(
                common.discover_skills("lead"),
                ["global-skill", "profile-skill"],
            )

    def test_discover_local_skills_uses_current_bundled_manifest(self):
        skills = self.home / "skills"
        for name in ("bundled", "custom"):
            skill = skills / name
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("# Skill\n", encoding="utf-8")
        (skills / ".bundled_manifest").write_text(
            "bundled:abc123\n", encoding="utf-8"
        )

        with patch.dict(os.environ, {"HERMES_HOME": str(self.home)}):
            self.assertEqual(common.discover_local_skills("default"), ["custom"])

    def test_ensure_global_skills_visible_uses_current_hermes_home(self):
        with (
            patch.dict(os.environ, {"HERMES_HOME": str(self.home)}),
            patch.object(common, "find_hermes_python", return_value=("/fake/python", {})),
            patch.object(common.subprocess, "run") as run,
        ):
            common.ensure_global_skills_visible("lead")

        env = run.call_args.kwargs["env"]
        code = run.call_args.args[0][2]
        self.assertEqual(env["HERMES_HOME"], str(self.home / "profiles" / "lead"))
        self.assertIn(repr(str(self.home / "skills")), code)

    def test_list_profiles_uses_current_hermes_home(self):
        profiles = self.home / "profiles"
        for name in ("zeta", "alpha", ".hidden"):
            (profiles / name).mkdir(parents=True)
        (profiles / "not-a-directory").write_text("", encoding="utf-8")

        with patch.dict(os.environ, {"HERMES_HOME": str(self.home)}):
            self.assertEqual(common.list_profiles(), ["default", "alpha", "zeta"])


if __name__ == "__main__":
    unittest.main()
