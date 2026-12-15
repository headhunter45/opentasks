"""Tests for the shared sort/filter layer (ffa271)."""

import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from ot.cli import main
from ot.listing import (
    ListOptionError,
    SortField,
    filter_presence,
    join_sort_values,
    matches_any,
    ordered_key,
    parse_sort,
    sort_items,
)

FIELDS = [
    SortField("name", lambda d: d["name"]),
    SortField("n", lambda d: d.get("n"), ("number",)),
]
ROWS = [{"name": "b", "n": 2}, {"name": "a", "n": None}, {"name": "c", "n": 1}, {"name": "a", "n": 3}]


class TestListingHelpers(unittest.TestCase):
    def names(self, rows):
        return [(r["name"], r["n"]) for r in rows]

    def test_multi_field_sort_and_direction(self):
        self.assertEqual(
            self.names(sort_items(ROWS, ["name,-n"], FIELDS)),
            [("a", 3), ("a", None), ("b", 2), ("c", 1)],
        )
        self.assertEqual(self.names(sort_items(ROWS, ["number:desc"], FIELDS))[0], ("a", 3))

    def test_none_values_sort_last_both_ways(self):
        self.assertEqual(self.names(sort_items(ROWS, ["n"], FIELDS))[-1], ("a", None))
        self.assertEqual(self.names(sort_items(ROWS, ["-n"], FIELDS))[-1], ("a", None))

    def test_no_sort_keeps_order_and_reverse_flips(self):
        self.assertEqual(sort_items(ROWS, None, FIELDS), ROWS)
        self.assertEqual(sort_items(ROWS, None, FIELDS, reverse=True), ROWS[::-1])

    def test_errors(self):
        with self.assertRaises(ListOptionError) as cm:
            parse_sort(["bogus"], FIELDS)
        self.assertIn("Allowed: name, n", str(cm.exception))
        with self.assertRaises(ListOptionError):
            parse_sort(["name:sideways"], FIELDS)

    def test_ordered_key_follows_configured_order(self):
        key = ordered_key(["triage", "planned", "in_progress"])
        values = ["zzz", "in-progress", "triage", "planned", "aaa"]
        self.assertEqual(sorted(values, key=key), ["triage", "planned", "in-progress", "aaa", "zzz"])

    def test_join_sort_values(self):
        self.assertEqual(join_sort_values(["task", "list", "--sort", "-created", "-r"]),
                         ["task", "list", "--sort=-created", "-r"])
        self.assertEqual(join_sort_values(["--sort", "title"]), ["--sort", "title"])

    def test_presence_and_matching(self):
        self.assertEqual(filter_presence([0, 1, 2], True, lambda x: x), [1, 2])
        self.assertEqual(filter_presence([0, 1, 2], False, lambda x: x), [0])
        self.assertEqual(filter_presence([0, 1], None, lambda x: x), [0, 1])
        self.assertTrue(matches_any("In-Progress", ["in_p"]))
        self.assertTrue(matches_any("Release Alpha", ["alp"], "contains"))
        self.assertFalse(matches_any("Release Alpha", ["alp"], "prefix"))
        self.assertTrue(matches_any("x", []))


class TestListCommandsSortAndFilter(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        sample_src = Path(__file__).resolve().parent.parent / "examples" / "sample-project"
        shutil.copytree(sample_src, self.root, dirs_exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            ret = main(["-C", str(self.root), *args])
        return ret, out.getvalue(), err.getvalue()

    def task_ids(self, *args):
        ret, out, err = self.run_main("task", "list", *args, "--json")
        self.assertEqual(ret, 0, err)
        return [d["short_id"] for d in json.loads(out)]

    def test_task_list_sorts_by_configured_status_order(self):
        # triage < planned < in_progress, ties keep the default order
        self.assertEqual(self.task_ids("--sort", "status"), ["333333", "444444", "222222", "111111"])
        self.assertEqual(self.task_ids("--sort", "-status,title"), ["222222", "111111", "444444", "333333"])
        self.assertEqual(self.task_ids("--sort", "id", "--reverse"), ["444444", "333333", "222222", "111111"])

    def test_task_list_presence_filters(self):
        self.run_main("task", "comment", "Release Alpha", "first", "--force")
        self.run_main("task", "comment", "Release Alpha", "second", "--force")
        self.run_main("task", "comment", "444444", "only", "--force")
        # 222222 already has comments in the sample project
        self.assertEqual(self.task_ids("--has-comments", "--sort", "-comments")[0], "111111")
        self.assertEqual(sorted(self.task_ids("--has-comments")), ["111111", "222222", "444444"])
        self.assertEqual(self.task_ids("--no-comments"), ["333333"])
        self.assertEqual(self.task_ids("--has-dependencies"), ["333333"])
        self.assertNotIn("333333", self.task_ids("--no-dependencies"))

    def test_title_filter_matches_substring(self):
        self.assertEqual(self.task_ids("--title", "crash"), ["333333"])
        self.assertEqual(sorted(self.task_ids("--title", "release,pipeline")), ["111111", "444444"])

    def test_task_find_sorts(self):
        ret, out, err = self.run_main("task", "find", "e", "--title", "--sort", "-title", "--json")
        self.assertEqual(ret, 0, err)
        titles = [d["title"] for d in json.loads(out)]
        self.assertEqual(titles, sorted(titles, key=str.lower, reverse=True))

    def test_unknown_sort_field_fails(self):
        for cmd in (("task", "list"), ("task", "find", "x"), ("meeting", "list")):
            ret, _, err = self.run_main(*cmd, "--sort", "bogus")
            self.assertEqual(ret, 1, cmd)
            self.assertIn("Unknown sort field 'bogus'", err)

    def test_meeting_list_sort_and_comma_filters(self):
        for mtype in ("planning", "grooming", "retrospective"):
            self.assertEqual(self.run_main("meeting", "start", "-t", mtype, "--no-edit", "--force")[0], 0)
        ret, out, err = self.run_main("meeting", "list", "-t", "planning,groom", "--sort", "type", "--json")
        self.assertEqual(ret, 0, err)
        # meeting.types order: grooming, planning, retrospective, ideation
        self.assertEqual([m["type"] for m in json.loads(out)], ["grooming", "planning"])
        ret, out, _ = self.run_main("meeting", "list", "--sort", "-type", "--json")
        self.assertEqual([m["type"] for m in json.loads(out)], ["retrospective", "planning", "grooming"])

    def test_attachment_list_sort(self):
        for name, size in (("b.txt", 5), ("a.txt", 50), ("c.txt", 1)):
            f = self.root / name
            f.write_text("x" * size, encoding="utf-8")
            self.assertEqual(self.run_main("attachment", "add", "111111", str(f), "--force")[0], 0)
        ret, out, err = self.run_main("attachment", "list", "111111", "--sort", "-size", "--json")
        self.assertEqual(ret, 0, err)
        self.assertEqual([e["filename"] for e in json.loads(out)], ["a.txt", "b.txt", "c.txt"])
        ret, out, _ = self.run_main("attachment", "list", "111111", "--reverse", "--json")
        self.assertEqual([e["filename"] for e in json.loads(out)], ["c.txt", "b.txt", "a.txt"])


if __name__ == "__main__":
    unittest.main()
