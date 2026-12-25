from __future__ import annotations

import unittest

from dsa.adapters import atcoder, codeforces, generic, leetcode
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

    def test_solve_from_submission(self):
        sub = {"id": 2, "problem_id": "abc300_a", "contest_id": "abc300", "epoch_second": 20, "language": "Python (CPython 3.11.4)"}
        solve = atcoder.solve_from_submission(sub, self.PROBLEMS, self.MODELS)
        self.assertEqual(solve.slug, "abc300-a")
        self.assertEqual(solve.title, "N-choice question")
        self.assertEqual(solve.url, "https://atcoder.jp/contests/abc300/tasks/abc300_a")
        self.assertEqual(solve.rating, 1234)
        self.assertEqual(solve.difficulty, "Medium")
        self.assertEqual(solve.submission_id, "2")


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

    def test_normalize_platform(self):
        self.assertEqual(generic.normalize_platform("LC"), "leetcode")
        self.assertEqual(generic.normalize_platform("GeeksforGeeks"), "geeksforgeeks")
        self.assertEqual(generic.normalize_platform("HR"), "hackerrank")


if __name__ == "__main__":
    unittest.main()
