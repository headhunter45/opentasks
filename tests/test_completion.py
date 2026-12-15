"""Tests for bash/zsh tab completion (2c69de)."""

import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from ot.cli import main
from ot.completion import DIRS, FILES, complete, run_complete
from ot.packaging import build_zipapp_artifact

SAMPLE = Path(__file__).resolve().parent.parent / "examples" / "sample-project"
SRC = Path(__file__).resolve().parent.parent / "src"


def values(words):
    result = complete(words)
    return result if isinstance(result, str) else [v for v, _ in result]


class TestCompleter(unittest.TestCase):
    def c(self, *words):
        return values(["-C", str(SAMPLE), *words])

    def test_subcommands_and_nested_commands(self):
        top = values([""])
        for name in ("task", "init", "upgrade", "completion", "meeting"):
            self.assertIn(name, top)
        self.assertNotIn("__complete", top)
        self.assertEqual(values(["ta"]), ["task"])
        self.assertEqual(self.c("task", "st"), ["status"])
        self.assertIn("add-dependency", self.c("task", ""))

    def test_subcommand_descriptions(self):
        result = dict(complete(["task", "st"]))
        self.assertEqual(result["status"], "Update work item status")

    def test_options(self):
        self.assertIn("--status", self.c("task", "list", "--st"))
        self.assertEqual(self.c("upgrade", "--no-"), ["--no-launcher"])
        self.assertIn("--width", values(["--wi"]))

    def test_work_item_ids(self):
        self.assertEqual(self.c("task", "show", "33"), ["333333"])
        self.assertEqual(sorted(self.c("task", "status", "")), ["111111", "222222", "333333", "444444"])
        self.assertEqual(self.c("task", "add-dependency", "111111", "44"), ["444444"])
        self.assertEqual(self.c("task", "update", "111111", "--parent", "22"), ["222222"])
        result = dict(complete(["-C", str(SAMPLE), "task", "show", "33"]))
        self.assertEqual(result["333333"], "Fix Login Crash on Null Password")

    def test_sort_fields(self):
        self.assertEqual(self.c("task", "list", "--sort", "sta"), ["status"])
        self.assertEqual(self.c("task", "find", "x", "--sort", "title,com"), ["title,comments"])
        self.assertEqual(self.c("meeting", "list", "--sort", "st"), ["status", "started"])
        self.assertIn("size", self.c("attachment", "list", "111111", "--sort", ""))

    def test_config_values(self):
        self.assertEqual(self.c("task", "status", "111111", "pl"), ["planned"])
        self.assertEqual(self.c("task", "list", "-s", "in"), ["in_progress"])
        self.assertEqual(self.c("task", "list", "--status=in"), ["in_progress"])
        self.assertEqual(self.c("task", "list", "-s", "planned,tr"), ["planned,triage"])
        self.assertIn("bug", self.c("task", "create", "--type", ""))
        self.assertIn("small", self.c("task", "update", "1", "--size", ""))
        self.assertEqual(sorted(self.c("meeting", "list", "--status", "")), ["active", "ended"])
        self.assertIn("grooming", self.c("meeting", "start", "--type", ""))

    def test_other_enumerations_and_paths(self):
        self.assertIn("workItem.sizes", self.c("config", "get", "workItem.si"))
        self.assertEqual(self.c("schema", "w"), ["work-item"])
        self.assertEqual(values(["completion", ""]), ["bash", "zsh"])
        self.assertEqual(values(["init", ""]), DIRS)
        self.assertEqual(self.c("attachment", "add", "111111", ""), FILES)

    def test_options_already_consumed_values_are_skipped(self):
        # `-s planned` is consumed, so the next word is the positional ids list.
        self.assertIn("444444", self.c("task", "list", "-s", "planned", "44"))

    def test_run_complete_never_fails_or_writes_stderr(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(run_complete(["bash", "--", "-C", "/nonexistent", "task", "show", ""]), 0)
            self.assertEqual(main(["__complete", "zsh", "--", "task", "list", "--bogus=", ""]), 0)
        self.assertEqual(err.getvalue(), "")

    def test_protocol_output(self):
        out = io.StringIO()
        with redirect_stdout(out):
            main(["__complete", "bash", "--", "-C", str(SAMPLE), "task", "show", "33"])
        self.assertEqual(out.getvalue(), "333333\tFix Login Crash on Null Password\n")

    def test_completion_command_prints_scripts(self):
        for shell, marker in (("bash", "complete -F _ot_completion ot oat"), ("zsh", "compdef _ot ot oat")):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["completion", shell]), 0)
            self.assertIn(marker, out.getvalue())


class TestShellScripts(unittest.TestCase):
    """Run the generated scripts in real shells against a packaged `ot` and a project's `./oat`."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.bin = cls.tmp / "bin"
        build_zipapp_artifact(SRC, cls.bin / "ot", "0.9.0")
        os.chmod(cls.bin / "ot", 0o755)
        cls.proj = cls.tmp / "proj"
        shutil.copytree(SAMPLE, cls.proj)
        cls.env = dict(os.environ)
        cls.env.pop("PYTHONPATH", None)
        cls.env["PATH"] = f"{cls.bin}{os.pathsep}{cls.env['PATH']}"
        cls.env["OT_USER_HOME"] = str(cls.tmp / "home")
        cls.env["OT_OFFLINE"] = "1"
        res = subprocess.run(
            ["ot", "init", "--no-binary", "."], cwd=cls.proj, env=cls.env, capture_output=True, text=True
        )
        assert res.returncode == 0, res.stderr
        # Install the packaged binary as the project's configured version so ./oat runs it.
        cached = cls.tmp / "home" / "versions" / "0.9.0"
        cached.mkdir(parents=True)
        shutil.copy2(cls.bin / "ot", cached / "ot.zipapp")
        res = subprocess.run(["ot", "upgrade", "--version", "0.9.0", "--no-launcher"],
                             cwd=cls.proj, env=cls.env, capture_output=True, text=True)
        assert res.returncode == 0, res.stdout + res.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def shell(self, shell, script):
        res = subprocess.run([shell, "-c", script], cwd=self.proj, env=self.env, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout

    @unittest.skipUnless(Path("/bin/bash").exists(), "bash not available")
    def test_bash_script(self):
        out = self.shell("/bin/bash", r'''
eval "$(ot completion bash)"
t() { COMP_WORDS=("$@"); COMP_CWORD=$(( ${#COMP_WORDS[@]} - 1 )); COMPREPLY=(); _ot_completion; echo "${COMPREPLY[*]}"; }
t ot task st
t ./oat task show 33
t ot task list --status = in
t ot task list --status =
t ot init .o
''')
        lines = out.splitlines()
        self.assertEqual(lines[0], "status")
        self.assertEqual(lines[1], "333333")
        self.assertEqual(lines[2], "in_progress")
        self.assertIn("=planned", lines[3].split())
        self.assertEqual(lines[4], ".ot")

    @unittest.skipUnless(shutil.which("zsh"), "zsh not available")
    def test_zsh_script(self):
        out = self.shell("zsh", r'''
compdef() { :; }
eval "$(ot completion zsh)"
compset() { :; }
_describe() { print -r -- "${(j: :)${(P)4}}" }
_files() { print -r -- "files $*" }
t() { words=("$@"); CURRENT=$#words; _ot }
t ot task st
t ./oat task show 33
t ot task list --status=in
t ot init ""
''')
        lines = out.splitlines()
        self.assertEqual(lines[0], "status:Update work item status")
        self.assertEqual(lines[1], "333333:Fix Login Crash on Null Password")
        self.assertTrue(lines[2].startswith("in_progress:"))
        self.assertEqual(lines[3], "files -/")


if __name__ == "__main__":
    unittest.main()
