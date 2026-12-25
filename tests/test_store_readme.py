from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dsa.models import Solve
from dsa.readme import END_MARKER, START_MARKER, write_readme
from dsa.service import log_payload, sync_platforms, write_solves
from dsa.store import Repo


def make_solve(**overrides) -> Solve:
    values = {
        "platform": "leetcode",
        "problem_id": "1",
        "title": "Two Sum",
        "slug": "0001-two-sum",
        "url": "https://leetcode.com/problems/two-sum/",
        "difficulty": "Easy",
        "tags": ["Array", "Hash Table"],
        "rating": None,
        "language": "Python3",
        "code": "class Solution:\n    pass",
        "submission_id": "10",
        "solved_at": "2026-12-25T10:00:00Z",
        "source": "cron",
    }
    values.update(overrides)
    return Solve(**values)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = Repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_write_creates_entry(self):
        result = self.repo.write_solve(make_solve())
        self.assertTrue(result["created"])
        self.assertTrue(result["updated"])
        self.assertTrue(result["has_code"])
        entry = self.repo.entry_dir("leetcode", "0001-two-sum")
        meta = json.loads((entry / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["platform"], "leetcode")
        self.assertEqual(meta["title"], "Two Sum")
        self.assertEqual(meta["difficulty"], "Easy")
        self.assertEqual(meta["tags"], ["Array", "Hash Table"])
        self.assertTrue(meta["has_code"])
        self.assertEqual(meta["language"], "Python3")
        self.assertEqual(meta["solved_at"], "2026-12-25T10:00:00Z")
        self.assertTrue((entry / "solution.py").exists())
        self.assertIn("class Solution:", (entry / "solution.py").read_text(encoding="utf-8"))
        notes = (entry / "notes.md").read_text(encoding="utf-8")
        self.assertIn("# Two Sum", notes)
        self.assertIn("## Approach", notes)

    def test_second_write_is_idempotent(self):
        self.repo.write_solve(make_solve())
        result = self.repo.write_solve(make_solve())
        self.assertFalse(result["created"])
        self.assertFalse(result["updated"])

    def test_existing_code_and_notes_are_never_clobbered(self):
        self.repo.write_solve(make_solve())
        entry = self.repo.entry_dir("leetcode", "0001-two-sum")
        (entry / "solution.py").write_text("# my edited solution\n", encoding="utf-8")
        (entry / "notes.md").write_text("# Two Sum\n\n## Approach\nMy own notes.\n", encoding="utf-8")

        result = self.repo.write_solve(make_solve(code="different code", notes="Extra note"))
        self.assertFalse(result["created"])
        self.assertEqual((entry / "solution.py").read_text(encoding="utf-8"), "# my edited solution\n")
        notes = (entry / "notes.md").read_text(encoding="utf-8")
        self.assertIn("My own notes.", notes)
        self.assertIn("Extra note", notes)
        self.assertIn("## Additional notes", notes)

    def test_pending_entry_gets_enriched_by_userscript(self):
        pending = make_solve(language=None, code=None, submission_id="10", source="cron")
        first = self.repo.write_solve(pending)
        self.assertTrue(first["created"])
        self.assertFalse(first["has_code"])
        entry = self.repo.entry_dir("leetcode", "0001-two-sum")
        self.assertEqual(list(entry.glob("solution.*")), [])

        captured = make_solve(language="C++", code="int main(){}", source="userscript", submission_id="11", difficulty=None, tags=[])
        second = self.repo.write_solve(captured)
        self.assertFalse(second["created"])
        self.assertTrue(second["updated"])
        self.assertTrue(second["has_code"])
        self.assertTrue((entry / "solution.cpp").exists())
        meta = json.loads((entry / "meta.json").read_text(encoding="utf-8"))
        self.assertTrue(meta["has_code"])
        self.assertEqual(meta["language"], "C++")
        # metadata from the first write is preserved, not blanked
        self.assertEqual(meta["difficulty"], "Easy")
        self.assertEqual(meta["tags"], ["Array", "Hash Table"])
        self.assertEqual(meta["submission_id"], "10")

    def test_notes_template_with_initial_note(self):
        self.repo.write_solve(make_solve(notes="Use a hash map."))
        notes = (self.repo.entry_dir("leetcode", "0001-two-sum") / "notes.md").read_text(encoding="utf-8")
        self.assertIn("Use a hash map.", notes)

    def test_all_entries(self):
        self.repo.write_solve(make_solve())
        entries = self.repo.all_entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["_dir"], "problems/leetcode/0001-two-sum")
        self.assertTrue(entries[0]["_has_code"])
        self.assertFalse(entries[0]["_has_notes"])


class ReadmeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = Repo(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_readme_tables_and_markers(self):
        write_readme(self.repo)  # create initial empty README
        readme = (self.root / "README.md").read_text(encoding="utf-8")
        self.assertIn(START_MARKER, readme)
        self.assertIn(END_MARKER, readme)
        self.assertIn("No solves logged yet", readme)

        self.repo.write_solve(make_solve())
        self.repo.write_solve(
            make_solve(
                platform="codeforces",
                problem_id="158A",
                title="Next Round",
                slug="158a-next-round",
                url="https://codeforces.com/contest/158/problem/A",
                difficulty="Easy",
                tags=["implementation"],
                rating=800,
                language="GNU G++17",
                code="int main(){}",
                solved_at="2026-12-26T10:00:00Z",
            )
        )
        self.repo.write_solve(
            make_solve(
                platform="codeforces",
                problem_id="4A",
                title="Watermelon",
                slug="4a-watermelon",
                url="https://codeforces.com/contest/4/problem/A",
                difficulty="Easy",
                tags=[],
                rating=800,
                language=None,
                code=None,
                solved_at="2026-12-24T10:00:00Z",
            )
        )
        self.repo.write_solve(
            make_solve(
                platform="cses",
                problem_id="1068",
                title="Weird Algorithm",
                slug="1068-weird-algorithm",
                url="https://cses.fi/problemset/task/1068",
                difficulty=None,
                tags=["Introductory Problems"],
                rating=None,
                language="C++",
                code="int main(){}",
                solved_at="2026-12-23T10:00:00Z",
            )
        )
        changed = write_readme(self.repo)
        self.assertTrue(changed)
        readme = (self.root / "README.md").read_text(encoding="utf-8")
        self.assertIn("| LeetCode | 1 | 0 | 0 | 0 | **1** |", readme)
        self.assertIn("| Codeforces | 2 | 0 | 0 | 0 | **2** |", readme)
        self.assertIn("| CSES | 0 | 0 | 0 | 1 | **1** |", readme)
        self.assertIn("| **Total** | **3** | **0** | **0** | **1** | **4** |", readme)
        self.assertIn("[Two Sum](https://leetcode.com/problems/two-sum/)", readme)
        self.assertIn("[solution.py](problems/leetcode/0001-two-sum/solution.py)", readme)
        self.assertIn("[solution.cpp](problems/codeforces/158a-next-round/solution.cpp)", readme)
        self.assertIn("[Weird Algorithm](https://cses.fi/problemset/task/1068)", readme)
        self.assertIn("[solution.cpp](problems/cses/1068-weird-algorithm/solution.cpp)", readme)
        self.assertIn("Easy (800)", readme)
        self.assertIn("| pending |", readme)
        # Most recent solve first.
        self.assertLess(readme.index("Next Round"), readme.index("Two Sum"))
        # Second render makes no change.
        self.assertFalse(write_readme(self.repo))

    def test_custom_readme_content_preserved(self):
        (self.root / "README.md").write_text(
            "# My custom header\n\nIntro text.\n\n" + START_MARKER + "\nold\n" + END_MARKER + "\n\nMy custom footer\n",
            encoding="utf-8",
        )
        self.repo.write_solve(make_solve())
        write_readme(self.repo)
        readme = (self.root / "README.md").read_text(encoding="utf-8")
        self.assertIn("# My custom header", readme)
        self.assertIn("My custom footer", readme)
        self.assertNotIn("\nold\n", readme)
        self.assertIn("Two Sum", readme)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = Repo(self.root)
        self.config = {"git": {"auto_commit": True, "auto_push": True}, "platforms": {}}

    def tearDown(self):
        self.tmp.cleanup()

    def test_log_payload_no_git(self):
        payload = {
            "platform": "gfg",
            "url": "https://www.geeksforgeeks.org/problems/two-sum-with-zero-sum/1",
            "title": "Two Sum With Zero Sum",
            "language": "Python3",
            "code": "print(1)",
        }
        result = log_payload(self.repo, self.config, payload, do_git=False)
        self.assertTrue(result["ok"])
        self.assertTrue(result["created"])
        self.assertTrue(result["has_code"])
        self.assertEqual(result["path"], "problems/geeksforgeeks/two-sum-with-zero-sum")
        self.assertTrue((self.root / "README.md").exists())
        # Replay: no changes, README untouched.
        second = log_payload(self.repo, self.config, payload, do_git=False)
        self.assertFalse(second["created"])
        self.assertFalse(second["updated"])

    def test_log_payload_dry_run_writes_nothing(self):
        payload = {
            "platform": "gfg",
            "url": "https://www.geeksforgeeks.org/problems/foo/1",
            "title": "Foo",
        }
        result = log_payload(self.repo, self.config, payload, dry_run=True, do_git=False)
        self.assertTrue(result["created"])
        self.assertFalse((self.root / "problems").exists())
        self.assertFalse((self.root / "README.md").exists())

    def test_write_solves_counts(self):
        solved = [make_solve()]
        written = write_solves(self.repo, solved)
        self.assertEqual(len(written["created"]), 1)
        self.assertTrue(written["readme_changed"])
        again = write_solves(self.repo, solved)
        self.assertEqual(again["created"], [])
        self.assertEqual(again["updated"], [])
        self.assertEqual(len(again["unchanged"]), 1)
        self.assertFalse(again["readme_changed"])

    def test_sync_platforms_without_usernames_is_noop(self):
        config = {
            "platforms": {
                "leetcode": {"username": ""},
                "codeforces": {"username": ""},
                "atcoder": {"username": ""},
                "cses": {"enabled": True, "detail_limit": 25},
            },
            "git": {"auto_commit": True, "auto_push": True},
        }
        with mock.patch.dict(os.environ, {"CSES_SESSION": ""}, clear=False):
            result = sync_platforms(self.repo, config, do_git=False)
        self.assertEqual(result["created"], [])
        self.assertEqual(result["errors"], {})
        self.assertEqual(result["platforms"]["leetcode"]["skipped"], "no username configured")
        self.assertEqual(result["platforms"]["cses"]["skipped"], "no CSES_SESSION configured")
        self.assertFalse((self.root / "problems").exists())

    def test_sync_platforms_cses_disabled_skips_even_with_session(self):
        config = {
            "platforms": {"cses": {"enabled": False, "detail_limit": 25}},
            "git": {"auto_commit": True, "auto_push": True},
        }
        with mock.patch.dict(os.environ, {"CSES_SESSION": "dummy"}, clear=False):
            result = sync_platforms(self.repo, config, platforms=["cses"], do_git=False)
        self.assertEqual(result["errors"], {})
        self.assertEqual(result["platforms"]["cses"]["skipped"], "disabled in config.toml")

    def test_sync_platforms_respects_since_cutoff(self):
        old_solve = make_solve(problem_id="53", slug="0053-maximum-subarray", title="Maximum Subarray", solved_at="2026-10-30T10:00:00Z")
        new_solve = make_solve(problem_id="1929", slug="1929-concatenation-of-array", title="Concatenation of Array", solved_at="2026-12-24T10:00:00Z")
        config = {
            "platforms": {"leetcode": {"username": "ysh_192"}},
            "sync": {"since": "2026-12-23"},
            "git": {"auto_commit": True, "auto_push": True},
        }
        with mock.patch.dict("dsa.service.CRON_ADAPTERS", {"leetcode": lambda cfg: [old_solve, new_solve]}):
            result = sync_platforms(self.repo, config, platforms=["leetcode"], do_git=False)
        self.assertEqual(result["errors"], {})
        self.assertEqual(result["platforms"]["leetcode"]["fetched"], 1)
        self.assertEqual(result["created"], ["problems/leetcode/1929-concatenation-of-array"])
        self.assertFalse(self.repo.entry_dir("leetcode", "0053-maximum-subarray").exists())


if __name__ == "__main__":
    unittest.main()
