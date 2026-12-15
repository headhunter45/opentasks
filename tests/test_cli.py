"""Tests for CLI commands (task list, show, create, edit, comment, dependencies)."""

import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from ot.cli import main


class TestCLICommands(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.root = Path(self.tmpdir)
        # Copy sample project into temporary directory for isolated mutations
        sample_src = Path(__file__).resolve().parent.parent / "examples" / "sample-project"
        shutil.copytree(sample_src, self.root, dirs_exist_ok=True)


    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_cli_task_list(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main(["-C", str(self.root), "task", "list"])
        self.assertEqual(ret, 0)
        out = buf.getvalue()
        self.assertIn("Release Alpha", out)
        self.assertIn("Implement User Authentication", out)

    def test_cli_task_list_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main(["-C", str(self.root), "task", "list", "--json"])
        self.assertEqual(ret, 0)
        data = json.loads(buf.getvalue())
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 4)

    def test_cli_task_list_multi_column_and_prefix_filtering(self):
        # Sample project has:
        # - Release Alpha: epic, in_progress
        # - Implement User Authentication: feature, in_progress
        # - Fix Login Crash on Null Password: bug, triage
        # - Setup Continuous Integration Pipeline: chore, planned

        # Repeated flags: -s triage -s in_progress -s planned (OR within status)
        buf1 = io.StringIO()
        with redirect_stdout(buf1):
            ret = main(["-C", str(self.root), "task", "list", "-s", "triage", "-s", "in_progress", "-s", "planned", "--json"])
        self.assertEqual(ret, 0)
        data1 = json.loads(buf1.getvalue())
        self.assertEqual(len(data1), 4)

        # Comma-separated flags: -s triage,in_progress,planned
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            ret = main(["-C", str(self.root), "task", "list", "-s", "triage,in_progress,planned", "--json"])
        self.assertEqual(ret, 0)
        data2 = json.loads(buf2.getvalue())
        self.assertEqual(len(data2), 4)

        # AND across columns, OR within column: -s triage,planned -t bug,chore
        buf3 = io.StringIO()
        with redirect_stdout(buf3):
            ret = main(["-C", str(self.root), "task", "list", "-s", "triage,planned", "-t", "bug,chore", "--json"])
        self.assertEqual(ret, 0)
        data3 = json.loads(buf3.getvalue())
        titles3 = {item["title"] for item in data3}
        self.assertEqual(titles3, {"Fix Login Crash on Null Password", "Setup Continuous Integration Pipeline"})

        # Prefix matching from start of column value: -s tr,in matches triage and in_progress, not planned
        buf4 = io.StringIO()
        with redirect_stdout(buf4):
            ret = main(["-C", str(self.root), "task", "list", "-s", "tr,in", "--json"])
        self.assertEqual(ret, 0)
        data4 = json.loads(buf4.getvalue())
        titles4 = {item["title"] for item in data4}
        self.assertEqual(
            titles4,
            {"Release Alpha", "Implement User Authentication", "Fix Login Crash on Null Password"},
        )

        # WorkItemIndex.filter directly verifies prefix-from-start ('lan' does not match 'planned')
        from ot.scanner import load_index
        idx = load_index(self.root)
        filtered = idx.filter(status="tr,lan,in")
        self.assertEqual(
            {it.title for it in filtered},
            {"Release Alpha", "Implement User Authentication", "Fix Login Crash on Null Password"},
        )

    def test_cli_task_list_frontmatter_filters_and_validation(self):
        # --id and --title prefix matching
        buf_all = io.StringIO()
        with redirect_stdout(buf_all):
            main(["-C", str(self.root), "task", "list", "--json"])
        all_items = json.loads(buf_all.getvalue())
        first_short = all_items[0]["short_id"]

        buf_id = io.StringIO()
        with redirect_stdout(buf_id):
            ret = main(["-C", str(self.root), "task", "list", "--id", first_short[:4], "--json"])
        self.assertEqual(ret, 0)
        id_items = json.loads(buf_id.getvalue())
        self.assertEqual(len(id_items), 1)
        self.assertEqual(id_items[0]["short_id"], first_short)

        buf_title = io.StringIO()
        with redirect_stdout(buf_title):
            ret = main(["-C", str(self.root), "task", "list", "--title", "Release,Fix Login", "--json"])
        self.assertEqual(ret, 0)
        title_items = json.loads(buf_title.getvalue())
        self.assertEqual(
            {it["title"] for it in title_items},
            {"Release Alpha", "Fix Login Crash on Null Password"},
        )

        # Invalid --type prints allowed types and returns non-zero
        err_type = io.StringIO()
        with redirect_stderr(err_type):
            ret = main(["-C", str(self.root), "task", "list", "-t", "nonexistent"])
        self.assertEqual(ret, 1)
        self.assertIn("Allowed types:", err_type.getvalue())

        # Invalid --status (including middle substring like 'lan') prints allowed statuses and returns non-zero
        err_status = io.StringIO()
        with redirect_stderr(err_status):
            ret = main(["-C", str(self.root), "task", "list", "-s", "tr,lan,in"])
        self.assertEqual(ret, 1)
        self.assertIn("Allowed statuses:", err_status.getvalue())

        # --author substring and /regex/ matching against name and email
        buf_auth_sub = io.StringIO()
        with redirect_stdout(buf_auth_sub):
            ret = main(["-C", str(self.root), "task", "list", "--author", "example.com", "--json"])
        self.assertEqual(ret, 0)
        self.assertGreater(len(json.loads(buf_auth_sub.getvalue())), 0)

        buf_auth_re = io.StringIO()
        with redirect_stdout(buf_auth_re):
            ret = main(["-C", str(self.root), "task", "list", "--author", "/@example\\.com$/", "--json"])
        self.assertEqual(ret, 0)
        self.assertGreater(len(json.loads(buf_auth_re.getvalue())), 0)

        buf_auth_nomatch = io.StringIO()
        with redirect_stdout(buf_auth_nomatch):
            ret = main(["-C", str(self.root), "task", "list", "--author", "/^nobody@nowhere\\.org$/", "--json"])
        self.assertEqual(ret, 0)
        self.assertEqual(len(json.loads(buf_auth_nomatch.getvalue())), 0)

    def test_cli_task_list_positional_ids(self):
        buf_all = io.StringIO()
        with redirect_stdout(buf_all):
            main(["-C", str(self.root), "task", "list", "--json"])
        all_items = json.loads(buf_all.getvalue())
        id1 = all_items[0]["short_id"]
        id2 = all_items[1]["short_id"]

        # Space-separated positional IDs
        buf_space = io.StringIO()
        with redirect_stdout(buf_space):
            ret = main(["-C", str(self.root), "task", "list", id1, id2, "--json"])
        self.assertEqual(ret, 0)
        self.assertEqual({it["short_id"] for it in json.loads(buf_space.getvalue())}, {id1, id2})

        # Comma-separated positional IDs
        buf_comma = io.StringIO()
        with redirect_stdout(buf_comma):
            ret = main(["-C", str(self.root), "task", "list", f"{id1},{id2}", "--json"])
        self.assertEqual(ret, 0)
        self.assertEqual({it["short_id"] for it in json.loads(buf_comma.getvalue())}, {id1, id2})

        # Mix of matched and unmatched IDs in table mode: prints matched rows, errors on stderr, returns 1
        out_tbl = io.StringIO()
        err_tbl = io.StringIO()
        with redirect_stdout(out_tbl), redirect_stderr(err_tbl):
            ret = main(["-C", str(self.root), "task", "list", f"{id1},deadbeef"])
        self.assertEqual(ret, 1)
        self.assertIn(id1, out_tbl.getvalue())
        self.assertIn("deadbeef", err_tbl.getvalue())

        # Mix of matched and unmatched IDs in --json mode: includes {"id": "deadbeef", "exists": false}, returns 1
        out_json = io.StringIO()
        with redirect_stdout(out_json):
            ret = main(["-C", str(self.root), "task", "list", id1, "deadbeef", "--json"])
        self.assertEqual(ret, 1)
        data = json.loads(out_json.getvalue())
        self.assertEqual(len(data), 2)
        self.assertIn({"id": "deadbeef", "exists": False}, data)

    def test_cli_task_list_width(self):
        import os

        # Explicit --width 80 sets divider length to 80
        buf80 = io.StringIO()
        with redirect_stdout(buf80):
            ret = main(["-C", str(self.root), "task", "list", "--width", "80"])
        self.assertEqual(ret, 0)
        lines80 = buf80.getvalue().splitlines()
        self.assertEqual(len(lines80[1]), 80)

        # Explicit --width 140 sets divider length to 140
        buf140 = io.StringIO()
        with redirect_stdout(buf140):
            ret = main(["-C", str(self.root), "--width", "140", "task", "list"])
        self.assertEqual(ret, 0)
        lines140 = buf140.getvalue().splitlines()
        self.assertEqual(len(lines140[1]), 140)

        # Terminal width < 120 via COLUMNS defaults to 80; >= 120 uses full width
        old_cols = os.environ.get("COLUMNS")
        try:
            os.environ["COLUMNS"] = "100"
            buf_narrow = io.StringIO()
            with redirect_stdout(buf_narrow):
                main(["-C", str(self.root), "task", "list"])
            self.assertEqual(len(buf_narrow.getvalue().splitlines()[1]), 80)

            os.environ["COLUMNS"] = "150"
            buf_wide = io.StringIO()
            with redirect_stdout(buf_wide):
                main(["-C", str(self.root), "task", "list"])
            self.assertEqual(len(buf_wide.getvalue().splitlines()[1]), 150)
        finally:
            if old_cols is None:
                os.environ.pop("COLUMNS", None)
            else:
                os.environ["COLUMNS"] = old_cols

    def test_cli_task_show(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main(["-C", str(self.root), "task", "show", "Release Alpha"])
        self.assertEqual(ret, 0)
        out = buf.getvalue()
        self.assertIn("ID:", out)
        self.assertIn("Title:       Release Alpha", out)
        self.assertIn("Type:        epic", out)
        self.assertIn("Children:", out)

    def test_cli_task_create(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main([
                "-C",
                str(self.root),
                "task",
                "create",
                "--title",
                "New Test Feature",
                "--type",
                "feature",
                "--status",
                "planned",
                "--overview",
                "Testing CLI create",
                "--no-edit",
            ])
        self.assertEqual(ret, 0)
        self.assertIn("Created WorkItem", buf.getvalue())

        # Verify it now appears in list
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            main(["-C", str(self.root), "task", "list"])
        self.assertIn("New Test Feature", buf2.getvalue())

    def test_cli_task_create_positional_title(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main(["-C", str(self.root), "task", "create", "Fix Something"])
        self.assertEqual(ret, 0)
        self.assertIn("Created WorkItem", buf.getvalue())
        self.assertIn("Fix Something", buf.getvalue())

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            main(["-C", str(self.root), "task", "show", "Fix Something"])
        self.assertIn("Title:       Fix Something", buf2.getvalue())

    def test_cli_task_status(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main(["-C", str(self.root), "task", "status", "Setup Continuous Integration Pipeline", "completed"])
        self.assertEqual(ret, 0)
        self.assertIn("Updated status", buf.getvalue())

    def test_cli_task_update(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main([
                "-C",
                str(self.root),
                "task",
                "update",
                "Setup Continuous Integration Pipeline",
                "--title",
                "Setup CI/CD Pipeline",
                "--status",
                "in_progress",
                "--size",
                "large",
                "--tag",
                "ci,devops",
                "--overview",
                "Updated CI overview.",
            ])
        self.assertEqual(ret, 0)
        self.assertIn("Updated WorkItem", buf.getvalue())

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            main(["-C", str(self.root), "task", "show", "Setup CI/CD Pipeline"])
        out = buf2.getvalue()
        self.assertIn("Title:       Setup CI/CD Pipeline", out)
        self.assertIn("Status:      in_progress", out)
        self.assertIn("Size:        large", out)
        self.assertIn("Updated CI overview.", out)

    def test_cli_task_comment(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main(["-C", str(self.root), "task", "comment", "Release Alpha", "LGTM for alpha launch!"])
        self.assertEqual(ret, 0)
        self.assertIn("Added comment to", buf.getvalue())

    def test_cli_dependencies_flow(self):
        # Add dependency
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main([
                "-C",
                str(self.root),
                "task",
                "add-dependency",
                "Setup Continuous Integration Pipeline",
                "Fix Login Crash on Null Password",
            ])
        self.assertEqual(ret, 0)
        self.assertIn("Added dependency", buf.getvalue())

        # Get dependencies
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            ret2 = main(["-C", str(self.root), "task", "get-dependencies", "Setup Continuous Integration Pipeline"])
        self.assertEqual(ret2, 0)
        self.assertIn("Fix Login Crash", buf2.getvalue())

        # Remove dependency
        buf3 = io.StringIO()
        with redirect_stdout(buf3):
            ret3 = main([
                "-C",
                str(self.root),
                "task",
                "remove-dependency",
                "Setup Continuous Integration Pipeline",
                "Fix Login Crash on Null Password",
            ])
        self.assertEqual(ret3, 0)
        self.assertIn("Removed dependency", buf3.getvalue())

    def test_cli_task_edit_and_create_validation(self):
        import re
        import sys

        local_cfg = self.root / ".ot" / "config.local.json"
        try:
            # 1. Valid edit in ot task edit updates canonical file
            editor_script_valid = self.root / "editor_valid.py"
            editor_script_valid.write_text(
                "import sys, pathlib\n"
                "p = pathlib.Path(sys.argv[1])\n"
                "text = p.read_text()\n"
                "p.write_text(text.replace('status: planned', 'status: in_progress'))\n",
                encoding="utf-8",
            )
            local_cfg.write_text(
                json.dumps({"user": {"editor": f"{sys.executable} {editor_script_valid}"}}),
                encoding="utf-8",
            )

            out_ok = io.StringIO()
            err_ok = io.StringIO()
            with redirect_stdout(out_ok), redirect_stderr(err_ok):
                ret = main(["-C", str(self.root), "task", "edit", "Setup Continuous Integration Pipeline"])
            self.assertEqual(ret, 0)
            self.assertIn("Updated WorkItem", out_ok.getvalue())

            # 2. Invalid edit in ot task edit fails, preserves temp file, leaves canonical file untouched
            editor_script_invalid = self.root / "editor_invalid.py"
            editor_script_invalid.write_text(
                "import sys, pathlib\n"
                "p = pathlib.Path(sys.argv[1])\n"
                "text = p.read_text()\n"
                "p.write_text(text.replace('status: in_progress', 'status: invalid_status_xyz'))\n",
                encoding="utf-8",
            )
            local_cfg.write_text(
                json.dumps({"user": {"editor": f"{sys.executable} {editor_script_invalid}"}}),
                encoding="utf-8",
            )

            out_err = io.StringIO()
            err_err = io.StringIO()
            with redirect_stdout(out_err), redirect_stderr(err_err):
                ret_err = main(["-C", str(self.root), "task", "edit", "Setup Continuous Integration Pipeline"])
            self.assertEqual(ret_err, 1)
            err_text = err_err.getvalue()
            self.assertIn("Invalid status 'invalid_status_xyz'", err_text)
            self.assertIn("Edited content preserved at:", err_text)
            m = re.search(r"Edited content preserved at:\s*(.+)", err_text)
            self.assertIsNotNone(m)
            preserved_path = Path(m.group(1).strip())
            self.assertTrue(preserved_path.exists())
            preserved_path.unlink(missing_ok=True)

            # Verify canonical task still has status: in_progress
            show_buf = io.StringIO()
            with redirect_stdout(show_buf):
                main(["-C", str(self.root), "task", "show", "Setup Continuous Integration Pipeline"])
            self.assertIn("Status:      in_progress", show_buf.getvalue())

            # 3. Invalid edit in ot task create --edit fails and preserves temp file
            editor_script_create_invalid = self.root / "editor_create_invalid.py"
            editor_script_create_invalid.write_text(
                "import sys, pathlib\n"
                "p = pathlib.Path(sys.argv[1])\n"
                "text = p.read_text()\n"
                "p.write_text(text.replace('type: task', 'type: bogus_type'))\n",
                encoding="utf-8",
            )
            local_cfg.write_text(
                json.dumps({"user": {"editor": f"{sys.executable} {editor_script_create_invalid}"}}),
                encoding="utf-8",
            )

            out_c = io.StringIO()
            err_c = io.StringIO()
            with redirect_stdout(out_c), redirect_stderr(err_c):
                ret_c = main(["-C", str(self.root), "task", "create", "--title", "Bad Edit Task", "--edit"])
            self.assertEqual(ret_c, 1)
            err_c_text = err_c.getvalue()
            self.assertIn("Invalid type 'bogus_type'", err_c_text)
            self.assertIn("Edited content preserved at:", err_c_text)
            m2 = re.search(r"Edited content preserved at:\s*(.+)", err_c_text)
            self.assertIsNotNone(m2)
            Path(m2.group(1).strip()).unlink(missing_ok=True)
        finally:
            local_cfg.unlink(missing_ok=True)
            for f in ("editor_valid.py", "editor_invalid.py", "editor_create_invalid.py"):
                (self.root / f).unlink(missing_ok=True)

    def test_cli_meeting_start_end_list(self):
        # 1. Start a grooming meeting (--no-edit)
        out1 = io.StringIO()
        with redirect_stdout(out1):
            ret1 = main([
                "-C",
                str(self.root),
                "meeting",
                "start",
                "--type",
                "grooming",
                "--attendee",
                "Alice <alice@example.com>",
                "--no-edit",
            ])
        self.assertEqual(ret1, 0)
        self.assertIn("Started grooming meeting", out1.getvalue())

        # 2. Start a second active meeting (planning) to test multiple active meetings & ambiguity
        out2 = io.StringIO()
        with redirect_stdout(out2):
            ret2 = main(["-C", str(self.root), "meeting", "start", "-t", "planning", "--no-edit"])
        self.assertEqual(ret2, 0)

        # 3. List active meetings in JSON
        out_list = io.StringIO()
        with redirect_stdout(out_list):
            ret_list = main(["-C", str(self.root), "meeting", "list", "--status", "active", "--json"])
        self.assertEqual(ret_list, 0)
        active = json.loads(out_list.getvalue())
        self.assertEqual(len(active), 2)

        # 4. Ending without specifying target when 2 are active fails with ambiguity message
        err_amb = io.StringIO()
        with redirect_stderr(err_amb):
            ret_amb = main(["-C", str(self.root), "meeting", "end"])
        self.assertEqual(ret_amb, 1)
        self.assertIn("Multiple active meetings found", err_amb.getvalue())

        # 5. End grooming meeting by type, then end remaining active meeting without argument
        out_end1 = io.StringIO()
        with redirect_stdout(out_end1):
            ret_end1 = main(["-C", str(self.root), "meeting", "end", "grooming"])
        self.assertEqual(ret_end1, 0)
        self.assertIn("Ended grooming meeting", out_end1.getvalue())
        self.assertIn("pull request", out_end1.getvalue())

        out_end2 = io.StringIO()
        with redirect_stdout(out_end2):
            ret_end2 = main(["-C", str(self.root), "meeting", "end"])
        self.assertEqual(ret_end2, 0)
        self.assertIn("Ended planning meeting", out_end2.getvalue())

        # 6. Verify both are now ended
        out_ended = io.StringIO()
        with redirect_stdout(out_ended):
            main(["-C", str(self.root), "meeting", "list", "--status", "ended", "--json"])
        ended = json.loads(out_ended.getvalue())
        self.assertEqual(len(ended), 2)
        self.assertTrue(all(m["ended_at"] is not None for m in ended))

    def test_cli_attachment_commands(self):
        # 1. Create a task and sample source files
        main(["-C", str(self.root), "task", "create", "--title", "Attach Target", "--no-edit"])
        img_file = self.root / "sample.png"
        img_file.write_bytes(b"\x89PNG\r\n\x1a\n")
        doc_file = self.root / "notes.txt"
        doc_file.write_text("Attachment text payload", encoding="utf-8")

        try:
            # 2. Add image attachment with custom label
            out_add1 = io.StringIO()
            with redirect_stdout(out_add1):
                ret_add1 = main([
                    "-C",
                    str(self.root),
                    "attachment",
                    "add",
                    "AttachTarget",
                    str(img_file),
                    "--label",
                    "Crash Screenshot",
                ])
            self.assertEqual(ret_add1, 0)
            self.assertIn("Added attachment 'sample.png'", out_add1.getvalue())

            # 3. Add non-image attachment
            out_add2 = io.StringIO()
            with redirect_stdout(out_add2):
                ret_add2 = main([
                    "-C",
                    str(self.root),
                    "attachment",
                    "add",
                    "AttachTarget",
                    str(doc_file),
                ])
            self.assertEqual(ret_add2, 0)

            task_md = (self.root / ".ot" / "tasks" / "AttachTarget" / "index.md").read_text(encoding="utf-8")
            self.assertIn("![Crash Screenshot](attachments/sample.png)", task_md)
            self.assertIn("[notes.txt](attachments/notes.txt)", task_md)

            # 4. List attachments in JSON
            out_list = io.StringIO()
            with redirect_stdout(out_list):
                ret_list = main(["-C", str(self.root), "attachment", "list", "AttachTarget", "--json"])
            self.assertEqual(ret_list, 0)
            listed = json.loads(out_list.getvalue())
            self.assertEqual(len(listed), 2)
            self.assertEqual([a["name"] for a in listed], ["notes.txt", "sample.png"])

            # 5. Show attachment metadata
            out_show = io.StringIO()
            with redirect_stdout(out_show):
                ret_show = main(["-C", str(self.root), "attachment", "show", "AttachTarget", "sample.png", "--json"])
            self.assertEqual(ret_show, 0)
            shown = json.loads(out_show.getvalue())
            self.assertEqual(shown["name"], "sample.png")
            self.assertTrue(shown["is_image"])

            # 6. Remove attachment and verify file and link are removed
            out_rm = io.StringIO()
            with redirect_stdout(out_rm):
                ret_rm = main(["-C", str(self.root), "attachment", "remove", "AttachTarget", "sample.png"])
            self.assertEqual(ret_rm, 0)
            self.assertFalse((self.root / ".ot" / "tasks" / "AttachTarget" / "attachments" / "sample.png").exists())
            task_md_after = (self.root / ".ot" / "tasks" / "AttachTarget" / "index.md").read_text(encoding="utf-8")
            self.assertNotIn("attachments/sample.png", task_md_after)
            self.assertIn("[notes.txt](attachments/notes.txt)", task_md_after)
        finally:
            img_file.unlink(missing_ok=True)
            doc_file.unlink(missing_ok=True)

    def test_cli_schema_export(self):
        # 1. Export all schemas as a JSON bundle to stdout
        out_all = io.StringIO()
        with redirect_stdout(out_all):
            ret_all = main(["-C", str(self.root), "schema"])
        self.assertEqual(ret_all, 0)
        bundle = json.loads(out_all.getvalue())
        self.assertEqual(bundle["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertIn("config", bundle["$defs"])
        self.assertIn("work-item", bundle["$defs"])
        self.assertIn("meeting", bundle["$defs"])

        # 2. Export work-item schema and verify enum values reflect project configuration
        out_wi = io.StringIO()
        with redirect_stdout(out_wi):
            ret_wi = main(["-C", str(self.root), "schema", "work-item"])
        self.assertEqual(ret_wi, 0)
        wi_schema = json.loads(out_wi.getvalue())
        self.assertIn("task", wi_schema["properties"]["type"]["enum"])
        self.assertIn("triage", wi_schema["properties"]["status"]["enum"])

        # 3. Export config schema via `ot config schema`
        out_cfg = io.StringIO()
        with redirect_stdout(out_cfg):
            ret_cfg = main(["-C", str(self.root), "config", "schema"])
        self.assertEqual(ret_cfg, 0)
        cfg_schema = json.loads(out_cfg.getvalue())
        self.assertEqual(cfg_schema["title"], "Open Tasks Configuration")

        # 4. Export all schemas into a directory
        schema_dir = self.root / "exported_schemas"
        out_dir = io.StringIO()
        with redirect_stdout(out_dir):
            ret_dir = main(["-C", str(self.root), "schema", "all", "--output", f"{schema_dir}/"])
        self.assertEqual(ret_dir, 0)
        self.assertTrue((schema_dir / "config.schema.json").is_file())
        self.assertTrue((schema_dir / "work-item.schema.json").is_file())
        self.assertTrue((schema_dir / "meeting.schema.json").is_file())



class TestTaskAllowedValues(unittest.TestCase):
    """d4bf63: `ot task [--help] --types|--statuses|--sizes`."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / ".ot").mkdir()
        (self.root / ".ot" / "config.json").write_text(json.dumps({
            "workItem": {"statuses": {"review": {"label": "In Review", "description": "Awaiting review"}}},
        }), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_main(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            try:
                ret = main(list(args))
            except SystemExit as e:
                ret = e.code
        return ret, out.getvalue()

    def test_help_with_flags_lists_values_in_requested_order(self):
        ret, out = self.run_main("-C", str(self.root), "task", "--help", "--sizes", "--statuses")
        self.assertEqual(ret, 0)
        self.assertNotIn("usage:", out)
        self.assertLess(out.index("Sizes (workItem.sizes):"), out.index("Statuses (workItem.statuses):"))
        self.assertRegex(out, r"  medium\s+Medium\s+1 week")
        # Project overrides appear alongside the defaults
        self.assertRegex(out, r"  review\s+In Review\s+Awaiting review")
        self.assertRegex(out, r"  triage\s+Triage\s+Needs review")
        self.assertNotIn("Types", out)

    def test_flags_without_help(self):
        ret, out = self.run_main("-C", str(self.root), "task", "--types")
        self.assertEqual(ret, 0)
        self.assertRegex(out, r"  bug\s+Bug\s+Defect requiring fix")

    def test_works_outside_a_project(self):
        import os
        from unittest import mock

        empty = self.root / "empty"
        empty.mkdir()
        with mock.patch.dict(os.environ, {"OT_USER_HOME": str(self.root / "home")}):
            ret, out = self.run_main("-C", str(empty), "task", "--statuses")
        self.assertEqual(ret, 0)
        self.assertIn("in_progress", out)

    def test_plain_help_unchanged_and_lists_flags(self):
        ret, out = self.run_main("task", "--help")
        self.assertEqual(ret, 0)
        self.assertIn("usage: ot task", out)
        for flag in ("--types", "--statuses", "--sizes"):
            self.assertIn(flag, out)

    def test_subcommands_are_not_intercepted(self):
        ret, out = self.run_main("-C", str(self.root), "task", "list", "--status", "triage")
        self.assertEqual(ret, 0)
        self.assertNotIn("Statuses (", out)



class TestTaskFind(unittest.TestCase):
    """e78e2b: `ot task find <text>` across titles, descriptions and comments."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        sample_src = Path(__file__).resolve().parent.parent / "examples" / "sample-project"
        shutil.copytree(sample_src, self.root, dirs_exist_ok=True)
        self.run_main("task", "create", "Zebra Title Task", "--overview", "plain overview", "--no-edit", "--force")
        self.run_main("task", "create", "Second Item", "--overview", "Mentions ZEBRA here", "--type", "bug",
                      "--no-edit", "--force")
        self.run_main("task", "create", "Third Item", "--overview", "nothing", "--status", "planned",
                      "--no-edit", "--force")
        self.run_main("task", "comment", "Third Item", "a zebra in the comments", "--force")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            ret = main(["-C", str(self.root), *args])
        return ret, out.getvalue(), err.getvalue()

    def found(self, *args):
        ret, out, err = self.run_main("task", "find", *args, "--json")
        self.assertEqual(ret, 0, err)
        return {d["title"]: d["matched_in"] for d in json.loads(out)}

    def test_searches_all_fields_case_insensitively_by_default(self):
        self.assertEqual(self.found("zebra"), {
            "Zebra Title Task": ["title"],
            "Second Item": ["description"],
            "Third Item": ["comments"],
        })

    def test_field_flags_restrict_and_combine(self):
        self.assertEqual(list(self.found("zebra", "--title")), ["Zebra Title Task"])
        self.assertEqual(list(self.found("zebra", "--description")), ["Second Item"])
        self.assertEqual(list(self.found("zebra", "--comments")), ["Third Item"])
        self.assertEqual(sorted(self.found("zebra", "--title", "--comments")), ["Third Item", "Zebra Title Task"])

    def test_description_does_not_match_the_title_heading(self):
        self.assertEqual(self.found("Zebra Title", "--description"), {})

    def test_multi_word_text_and_list_filters(self):
        self.assertEqual(list(self.found("in", "the", "comments")), ["Third Item"])
        self.assertEqual(list(self.found("zebra", "--type", "bug")), ["Second Item"])
        self.assertEqual(list(self.found("zebra", "-s", "planned")), ["Third Item"])

    def test_table_output_and_no_matches(self):
        ret, out, _ = self.run_main("task", "find", "zebra")
        self.assertEqual(ret, 0)
        self.assertIn("ID       Title", out)
        self.assertIn("Zebra Title Task", out)
        ret, out, _ = self.run_main("task", "find", "okapi", "--title")
        self.assertEqual(ret, 0)
        self.assertIn('No work items match "okapi" in title.', out)

    def test_invalid_status_filter_fails(self):
        ret, _, err = self.run_main("task", "find", "zebra", "-s", "bogus")
        self.assertEqual(ret, 1)
        self.assertIn("Invalid status filter", err)


if __name__ == "__main__":
    unittest.main()
