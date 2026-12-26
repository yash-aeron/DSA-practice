# DSA Solutions

My solved data-structure & algorithm problems, auto-logged from the platforms I practice on.
Each entry under `problems/` holds the problem metadata, my accepted solution (when captured),
and my notes.

<!-- DSA:START -->
## Progress

| Platform | Easy | Medium | Hard | Other | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| LeetCode | 5 | 1 | 0 | 0 | **6** |
| Codeforces | 1 | 0 | 0 | 0 | **1** |
| CSES | 0 | 0 | 0 | 1 | **1** |
| **Total** | **6** | **1** | **0** | **1** | **8** |

## Recent solves

| Date | Problem | Platform | Difficulty | Code | Notes |
| --- | --- | --- | --- | --- | --- |
| 2026-12-26 | [Watermelon](https://codeforces.com/contest/4/problem/A) | Codeforces | Easy (800) | [solution.cpp](problems/codeforces/4a-watermelon/solution.cpp) | [notes](problems/codeforces/4a-watermelon/notes.md) |
| 2026-12-26 | [Weird Algorithm](https://cses.fi/problemset/task/1068) | CSES | — | [solution.cpp](problems/cses/1068-weird-algorithm/solution.cpp) | [notes](problems/cses/1068-weird-algorithm/notes.md) |
| 2026-12-26 | [Richest Customer Wealth](https://leetcode.com/problems/richest-customer-wealth/) | LeetCode | Easy | [solution.cpp](problems/leetcode/1672-richest-customer-wealth/solution.cpp) | [notes](problems/leetcode/1672-richest-customer-wealth/notes.md) |
| 2026-12-26 | [Running Sum of 1d Array](https://leetcode.com/problems/running-sum-of-1d-array/) | LeetCode | Easy | [solution.cpp](problems/leetcode/1480-running-sum-of-1d-array/solution.cpp) | [notes](problems/leetcode/1480-running-sum-of-1d-array/notes.md) |
| 2026-12-25 | [Bulb Switcher](https://leetcode.com/problems/bulb-switcher/) | LeetCode | Medium | [solution.cpp](problems/leetcode/0319-bulb-switcher/solution.cpp) | [notes](problems/leetcode/0319-bulb-switcher/notes.md) |
| 2026-12-25 | [Summary Ranges](https://leetcode.com/problems/summary-ranges/) | LeetCode | Easy | [solution.cpp](problems/leetcode/0228-summary-ranges/solution.cpp) | [notes](problems/leetcode/0228-summary-ranges/notes.md) |
| 2026-12-24 | [Concatenation of Array](https://leetcode.com/problems/concatenation-of-array/) | LeetCode | Easy | [solution.cpp](problems/leetcode/1929-concatenation-of-array/solution.cpp) | [notes](problems/leetcode/1929-concatenation-of-array/notes.md) |
| 2026-12-23 | [Two Sum](https://leetcode.com/problems/two-sum/) | LeetCode | Easy | [solution.cpp](problems/leetcode/0001-two-sum/solution.cpp) | [notes](problems/leetcode/0001-two-sum/notes.md) |
<!-- DSA:END -->

## How this repo works

- **Scheduled sync** (GitHub Actions, every 6 hours) polls LeetCode, Codeforces, AtCoder and CSES
  profiles for new accepted submissions and logs them with metadata. Add your usernames to
  `config.toml` to enable LeetCode, Codeforces and AtCoder. Codeforces and AtCoder don't expose
  source code via API, so sync logs those entries with `code: pending`; the userscript fills in the
  code when you solve in the browser. For LeetCode code during sync, optionally add a repo secret
  named `LEETCODE_SESSION` containing your leetcode.com session cookie. CSES has no public solved
  list API, so add a repo secret named `CSES_SESSION` containing your `PHPSESSID` cookie from
  cses.fi to enable scheduled CSES sync (including source code).
- **Browser userscript** (`userscript/dsa-logger.user.js`) captures accepted solutions straight
  from the editor or result page on LeetCode, Codeforces, AtCoder, CSES, GeeksforGeeks and
  HackerRank, then POSTs them to the local `dsa serve` daemon, which writes the entry and
  commits/pushes. If the daemon isn't running, payloads are queued in the browser and flushed the
  next time it is reachable. GeeksforGeeks and HackerRank have no public API, so the userscript is
  the only way they get logged.
- Entries live in `problems/<platform>/<problem>/` with `meta.json`, `solution.<ext>` (if captured)
  and `notes.md`. Sync only fills in missing metadata and **never overwrites your code or notes**.

### Userscript setup

1. Install [Tampermonkey](https://www.tampermonkey.net/) in your browser.
2. Tampermonkey dashboard -> Create a new script -> replace the template with the contents of
   `userscript/dsa-logger.user.js` and save.
3. In this repo run `python -m dsa serve` and leave it running while you solve.
4. Solve a problem as usual. When the platform shows Accepted (or Solved), the solve is written
   and pushed to the repo. The toast's **Add note** button lets you attach an approach note on the
   spot (or edit `notes.md` directly later).

### Local usage

```bash
python -m dsa sync                   # poll configured platforms once
python -m dsa serve                  # local endpoint for the userscript (127.0.0.1:8765)
python -m dsa log --file solve.json  # log a single solve from a JSON payload
python -m dsa status                 # show counts
python -m dsa readme                 # rebuild this README from logged entries
```

Configuration lives in `config.toml`.
