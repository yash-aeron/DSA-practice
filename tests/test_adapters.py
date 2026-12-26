from __future__ import annotations

import unittest
from unittest import mock

from dsa.adapters import atcoder, codeforces, cses, generic, leetcode
from dsa.adapters.base import slug_from_url, slugify
from dsa.languages import extension_for
from dsa.models import normalize_difficulty


class LanguageTests(unittest.TestCase):
    def test_extensions(self):
        cases = {
            "Python3": "py",
            "Python (CPython 3.11.4)": "py",
            "PyPy3 (7.3.0)": "py",
            "C++": "cpp",
            "C++17 (g++ 7.5)": "cpp",
            "GNU G++17 7.3.0": "cpp",
            "GNU G++20 11.2.0 (64 bit, winlibs)": "cpp",
            "C (gcc 7.5)": "c",
            "GNU GCC C11 5.1.0": "c",
            "C# 10 (.NET 6.0)": "cs",
            "Java 11": "java",
            "Java (OpenJDK 11.0.6)": "java",
            "JavaScript (Node.js)": "js",
            "TypeScript (3.8)": "ts",
            "Kotlin (1.3.70)": "kt",
            "Rust 1.75.0": "rs",
            "Go (1.14.1)": "go",
            "Ruby 3.0": "rb",
            "Django template": "txt",
            "Clojure (1.10)": "clj",
            None: "txt",
        }
        for language, expected in cases.items():
            with self.subTest(language=language):
                self.assertEqual(extension_for(language), expected)

    def test_normalize_difficulty(self):
        self.assertEqual(normalize_difficulty("Easy"), "Easy")
        self.assertEqual(normalize_difficulty("MEDIUM"), "Medium")
        self.assertEqual(normalize_difficulty("Hard"), "Hard")
        self.assertEqual(normalize_difficulty("School"), "Easy")
        self.assertIsNone(normalize_difficulty(None))


class LeetCodeTests(unittest.TestCase):
    def test_make_slug(self):
        self.assertEqual(leetcode.make_slug("1", "two-sum"), "0001-two-sum")
        self.assertEqual(leetcode.make_slug("1234", "x"), "1234-x")
        self.assertEqual(leetcode.make_slug(None, "two-sum"), "two-sum")

    def test_solve_from_meta(self):
        question = {
            "questionFrontendId": "1",
            "title": "Two Sum",
            "difficulty": "Easy",
            "topicTags": [{"name": "Array"}, {"name": "Hash Table"}],
        }
        solve = leetcode.solve_from_meta(
            title_slug="two-sum",
            title="Two Sum",
            question=question,
            submission_id="42",
            solved_at="2026-12-25T10:00:00Z",
            language="Python3",
            code="class Solution: pass",
        )
        self.assertEqual(solve.slug, "0001-two-sum")
        self.assertEqual(solve.url, "https://leetcode.com/problems/two-sum/")
        self.assertEqual(solve.problem_id, "1")
        self.assertEqual(solve.difficulty, "Easy")
        self.assertEqual(solve.tags, ["Array", "Hash Table"])
        self.assertEqual(solve.language, "Python3")
        self.assertEqual(solve.source, "cron")

    def test_parse_helpers(self):
        recent = leetcode.parse_recent({"recentAcSubmissionList": [{"id": "1"}]})
        self.assertEqual(len(recent), 1)
        self.assertEqual(leetcode.parse_question({"question": {"title": "X"}}), {"title": "X"})
        self.assertIsNone(leetcode.parse_details({"submissionDetails": None}))
        self.assertEqual(leetcode.parse_details({"submissionDetails": {"code": "x"}}), {"code": "x"})


class CodeforcesTests(unittest.TestCase):
    def _submission(self, sub_id, verdict, index, contest=158, rating=800, seconds=None):
        return {
            "id": sub_id,
            "contestId": contest,
            "creationTimeSeconds": seconds if seconds is not None else 1700000000 + sub_id,
            "verdict": verdict,
            "programmingLanguage": "GNU G++17 7.3.0",
            "problem": {
                "contestId": contest,
                "index": index,
                "name": "Next Round",
                "rating": rating,
                "tags": ["implementation"],
            },
        }

    def test_first_ac_per_problem(self):
        submissions = [
            self._submission(1, "WRONG_ANSWER", "A"),
            self._submission(2, "OK", "A", seconds=200),
            self._submission(3, "OK", "A", seconds=100),
            self._submission(4, "OK", "B", seconds=300),
            self._submission(5, "OK", "A", contest=170, seconds=400),
        ]
        picks = codeforces.first_ac_per_problem(submissions)
        self.assertEqual([s["id"] for s in picks], [3, 4, 5])

    def test_first_ac_per_problem_respects_since_epoch(self):
        submissions = [
            self._submission(1, "OK", "A", seconds=100),
            self._submission(2, "OK", "A", seconds=500),
            self._submission(3, "OK", "A", seconds=600),
        ]
        picks = codeforces.first_ac_per_problem(submissions, since_epoch=400)
        self.assertEqual([s["id"] for s in picks], [2])

    def test_solve_from_submission(self):
        solve = codeforces.solve_from_submission(self._submission(7, "OK", "A"))
        self.assertEqual(solve.platform, "codeforces")
        self.assertEqual(solve.problem_id, "158A")
        self.assertEqual(solve.slug, "158a-next-round")
        self.assertEqual(solve.url, "https://codeforces.com/contest/158/problem/A")
        self.assertEqual(solve.rating, 800)
        self.assertEqual(solve.difficulty, "Easy")
        self.assertEqual(solve.tags, ["implementation"])
        self.assertEqual(solve.language, "GNU G++17 7.3.0")
        self.assertIsNone(solve.code)


class AtCoderTests(unittest.TestCase):
    PROBLEMS = {"abc300_a": {"id": "abc300_a", "contest_id": "abc300", "name": "N-choice question", "title": "A"}}
    MODELS = {"abc300_a": {"difficulty": 1234.5}}

    def test_parse_submissions(self):
        subs = [
            {"id": 1, "problem_id": "abc300_a", "result": "WA", "epoch_second": 10, "language": "Python"},
            {"id": 2, "problem_id": "abc300_a", "result": "AC", "epoch_second": 20, "language": "Python (CPython 3.11.4)"},
            {"id": 3, "problem_id": "abc300_a", "result": "AC", "epoch_second": 15, "language": "PyPy3"},
            {"id": 4, "problem_id": "abc300_b", "result": "AC", "epoch_second": 30, "language": "C++ (GCC 9.2.1)"},
        ]
        picks = atcoder.parse_submissions(subs)
        self.assertEqual([s["id"] for s in picks], [3, 4])

    def test_parse_submissions_respects_since_epoch(self):
        subs = [
            {"id": 1, "problem_id": "abc300_a", "result": "AC", "epoch_second": 10},
            {"id": 2, "problem_id": "abc300_a", "result": "AC", "epoch_second": 50},
            {"id": 3, "problem_id": "abc300_a", "result": "AC", "epoch_second": 60},
        ]
        picks = atcoder.parse_submissions(subs, since_epoch=40)
        self.assertEqual([s["id"] for s in picks], [2])

    def test_solve_from_submission(self):
        sub = {"id": 2, "problem_id": "abc300_a", "contest_id": "abc300", "epoch_second": 20, "language": "Python (CPython 3.11.4)"}
        solve = atcoder.solve_from_submission(sub, self.PROBLEMS, self.MODELS)
        self.assertEqual(solve.slug, "abc300-a")
        self.assertEqual(solve.title, "N-choice question")
        self.assertEqual(solve.url, "https://atcoder.jp/contests/abc300/tasks/abc300_a")
        self.assertEqual(solve.rating, 1234)
        self.assertEqual(solve.difficulty, "Medium")
        self.assertEqual(solve.submission_id, "2")

    def test_fetch_submissions_uses_from_second_param(self):
        with mock.patch.object(atcoder, "request_json", return_value=[]) as mocked:
            result = atcoder._fetch_submissions("user", 10)
        self.assertEqual(result, [])
        url = mocked.call_args.args[0]
        self.assertIn("from_second=", url)
        self.assertNotIn("&from=", url)


class CSESTests(unittest.TestCase):
    PROBLEMSET_HTML = """
    <h2>General</h2>
    <ul class="task-list">
      <li class="text"><a href="/problemset/text/2433">Introduction</a>
    </ul>
    <h2>Introductory Problems</h2>
    <ul class="task-list">
      <li class="task"><a href="/problemset/task/1068">Weird Algorithm</a><span class="detail">1 / 2</span> <span class="task-score icon full"></span>
      <li class="task"><a href="/problemset/task/1083">Missing Number</a><span class="detail">1 / 2</span> <span class="task-score icon "></span>
    </ul>
    <h2>Dynamic Programming</h2>
    <ul class="task-list">
      <li class="task"><a href="/problemset/task/1633">Dice Combinations</a><span class="detail">1 / 2</span> <span class="task-score icon full"></span>
    </ul>
    """

    def test_make_slug(self):
        self.assertEqual(cses.make_slug("1068", "Weird Algorithm"), "1068-weird-algorithm")
        self.assertEqual(cses.make_slug("1068", None), "1068")

    def test_parse_problemset_unclosed_li(self):
        tasks = cses.parse_problemset(self.PROBLEMSET_HTML)
        self.assertEqual(
            tasks,
            [
                {"task_id": "1068", "title": "Weird Algorithm", "category": "Introductory Problems", "solved": True},
                {"task_id": "1083", "title": "Missing Number", "category": "Introductory Problems", "solved": False},
                {"task_id": "1633", "title": "Dice Combinations", "category": "Dynamic Programming", "solved": True},
            ],
        )

    def test_parse_task_accepted_submissions(self):
        html = """
        <ul class="sidebar">
          <li><a href="/problemset/result/111/">2026-12-20 10:00:00</a> <span class="task-score icon zero"></span>
          <li><a href="/problemset/result/222/">2026-12-21 11:00:00</a> <span class="task-score icon full"></span>
          <li><a href="/problemset/result/222/">2026-12-21 11:00:00</a> <span class="task-score icon full"></span>
        </ul>
        """
        self.assertEqual(cses.parse_task_accepted_submissions(html), ["222"])

    def test_parse_result_page_raw_pre(self):
        html = """
        <table class="summary-table">
          <tr><td>Task:</td><td><a href="/problemset/task/1068">Weird Algorithm</a></td></tr>
          <tr><td>Submission time:</td><td>2026-12-25 12:30:00 +0200</td></tr>
          <tr><td>Language:</td><td>C++</td></tr>
          <tr><td>Status:</td><td>READY</td></tr>
          <tr><td>Result:</td><td><span class="inline-score">ACCEPTED</span></td></tr>
        </table>
        <h2>Code</h2>
        <pre class="prettyprint linenums">
#include &lt;iostream&gt;
int main() { return 0; }
</pre>
        """
        parsed = cses.parse_result_page(html)
        self.assertEqual(parsed["task_id"], "1068")
        self.assertEqual(parsed["title"], "Weird Algorithm")
        self.assertEqual(parsed["language"], "C++")
        self.assertEqual(parsed["status"], "READY")
        self.assertEqual(parsed["result"], "ACCEPTED")
        self.assertEqual(parsed["solved_at"], "2026-12-25T10:30:00Z")
        self.assertEqual(parsed["code"], "#include <iostream>\nint main() { return 0; }")

    def test_parse_result_page_div_linenums(self):
        html = """
        <table class="summary-table">
          <tr><th>Task:</th><td><a href="/problemset/task/1068">Weird Algorithm</a></td></tr>
          <tr><th>Language:</th><td>Python3</td></tr>
          <tr><th>Status:</th><td>READY</td></tr>
          <tr><th>Result:</th><td>ACCEPTED</td></tr>
        </table>
        <pre class="prettyprint linenums"><div class="linenums"><div><span>n = int(input())</span></div><div><span></span></div><div><span>print(n)</span></div></div></pre>
        """
        parsed = cses.parse_result_page(html)
        self.assertEqual(parsed["code"], "n = int(input())\n\nprint(n)")

    def test_is_logged_out(self):
        self.assertTrue(cses.is_logged_out('<a class="account" href="/login">Login</a>'))
        self.assertFalse(cses.is_logged_out('<a class="account" href="/user/1">yash</a>'))


class GenericPayloadTests(unittest.TestCase):
    def test_slugs(self):
        self.assertEqual(slugify("Two Sum!"), "two-sum")
        self.assertEqual(
            slug_from_url("https://www.geeksforgeeks.org/problems/two-sum-with-zero-sum/1"),
            "two-sum-with-zero-sum",
        )
        self.assertEqual(
            slug_from_url("https://www.hackerrank.com/challenges/simple-array-sum/problem"),
            "simple-array-sum",
        )

    def test_gfg_payload(self):
        payload = {
            "platform": "gfg",
            "url": "https://www.geeksforgeeks.org/problems/two-sum-with-zero-sum/1",
            "title": "Two Sum With Zero Sum",
            "language": "Python3",
            "code": "print(1)",
            "difficulty": "Medium",
            "tags": "Hash, Two Pointers",
            "notes": "Use a hash map.",
        }
        solve = generic.solve_from_payload(payload)
        self.assertEqual(solve.platform, "geeksforgeeks")
        self.assertEqual(solve.slug, "two-sum-with-zero-sum")
        self.assertEqual(solve.tags, ["Hash", "Two Pointers"])
        self.assertEqual(solve.difficulty, "Medium")
        self.assertEqual(solve.notes, "Use a hash map.")
        self.assertTrue(solve.solved_at)
        self.assertEqual(solve.source, "userscript")

    def test_codeforces_payload_without_network(self):
        payload = {
            "platform": "cf",
            "url": "https://codeforces.com/contest/158/problem/A",
            "title": "Next Round",
            "language": "GNU G++17",
            "code": "int main(){}",
            "rating": 800,
        }
        solve = generic.solve_from_payload(payload)
        self.assertEqual(solve.problem_id, "158A")
        self.assertEqual(solve.slug, "158a-next-round")
        self.assertEqual(solve.rating, 800)
        self.assertEqual(solve.difficulty, "Easy")
        self.assertEqual(solve.url, "https://codeforces.com/contest/158/problem/A")

    def test_hackerrank_payload(self):
        payload = {
            "platform": "hackerrank",
            "url": "https://www.hackerrank.com/challenges/simple-array-sum/problem",
            "language": "Python 3",
            "code": "print(sum(map(int, input().split())))",
        }
        solve = generic.solve_from_payload(payload)
        self.assertEqual(solve.platform, "hackerrank")
        self.assertEqual(solve.slug, "simple-array-sum")
        self.assertEqual(solve.title, "Simple Array Sum")

    def test_missing_url_raises(self):
        with self.assertRaises(ValueError):
            generic.solve_from_payload({"platform": "gfg"})

    def test_cses_payload_without_network(self):
        payload = {
            "platform": "cses",
            "url": "https://cses.fi/problemset/task/1068",
            "title": "Weird Algorithm",
            "tags": ["Introductory Problems"],
            "language": "C++",
            "code": "int main(){}",
            "submission_id": "999",
        }
        solve = generic.solve_from_payload(payload)
        self.assertEqual(solve.platform, "cses")
        self.assertEqual(solve.problem_id, "1068")
        self.assertEqual(solve.slug, "1068-weird-algorithm")
        self.assertEqual(solve.url, "https://cses.fi/problemset/task/1068")
        self.assertEqual(solve.tags, ["Introductory Problems"])
        self.assertEqual(solve.submission_id, "999")
        self.assertEqual(solve.source, "userscript")

    def test_normalize_platform(self):
        self.assertEqual(generic.normalize_platform("LC"), "leetcode")
        self.assertEqual(generic.normalize_platform("GeeksforGeeks"), "geeksforgeeks")
        self.assertEqual(generic.normalize_platform("HR"), "hackerrank")
        self.assertEqual(generic.normalize_platform("CSES"), "cses")


if __name__ == "__main__":
    unittest.main()
