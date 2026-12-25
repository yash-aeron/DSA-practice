# DSA Solutions

My solved data-structure & algorithm problems, auto-logged from the platforms I practice on.
Each entry under `problems/` holds the problem metadata, my accepted solution (when captured),
and my notes.

<!-- DSA:START -->
## Progress

| Platform | Easy | Medium | Hard | Other | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| LeetCode | 13 | 7 | 0 | 0 | **20** |
| Codeforces | 3 | 0 | 0 | 0 | **3** |
| **Total** | **16** | **7** | **0** | **0** | **23** |

## Recent solves

| Date | Problem | Platform | Difficulty | Code | Notes |
| --- | --- | --- | --- | --- | --- |
| 2026-12-25 | [Bulb Switcher](https://leetcode.com/problems/bulb-switcher/) | LeetCode | Medium | pending | [notes](problems/leetcode/0319-bulb-switcher/notes.md) |
| 2026-12-25 | [Summary Ranges](https://leetcode.com/problems/summary-ranges/) | LeetCode | Easy | pending | [notes](problems/leetcode/0228-summary-ranges/notes.md) |
| 2026-12-24 | [Concatenation of Array](https://leetcode.com/problems/concatenation-of-array/) | LeetCode | Easy | pending | [notes](problems/leetcode/1929-concatenation-of-array/notes.md) |
| 2026-10-30 | [Maximal Score After Applying K Operations](https://leetcode.com/problems/maximal-score-after-applying-k-operations/) | LeetCode | Medium | pending | [notes](problems/leetcode/2530-maximal-score-after-applying-k-operations/notes.md) |
| 2026-10-30 | [Binary Tree Level Order Traversal](https://leetcode.com/problems/binary-tree-level-order-traversal/) | LeetCode | Medium | pending | [notes](problems/leetcode/0102-binary-tree-level-order-traversal/notes.md) |
| 2026-10-30 | [Move Zeroes](https://leetcode.com/problems/move-zeroes/) | LeetCode | Easy | pending | [notes](problems/leetcode/0283-move-zeroes/notes.md) |
| 2026-10-30 | [Maximum Subarray](https://leetcode.com/problems/maximum-subarray/) | LeetCode | Medium | pending | [notes](problems/leetcode/0053-maximum-subarray/notes.md) |
| 2026-10-29 | [Lowest Common Ancestor of a Binary Tree](https://leetcode.com/problems/lowest-common-ancestor-of-a-binary-tree/) | LeetCode | Medium | pending | [notes](problems/leetcode/0236-lowest-common-ancestor-of-a-binary-tree/notes.md) |
| 2026-10-29 | [Path Sum](https://leetcode.com/problems/path-sum/) | LeetCode | Easy | pending | [notes](problems/leetcode/0112-path-sum/notes.md) |
| 2026-10-29 | [Symmetric Tree](https://leetcode.com/problems/symmetric-tree/) | LeetCode | Easy | pending | [notes](problems/leetcode/0101-symmetric-tree/notes.md) |
| 2026-10-29 | [Same Tree](https://leetcode.com/problems/same-tree/) | LeetCode | Easy | pending | [notes](problems/leetcode/0100-same-tree/notes.md) |
| 2026-10-29 | [Invert Binary Tree](https://leetcode.com/problems/invert-binary-tree/) | LeetCode | Easy | pending | [notes](problems/leetcode/0226-invert-binary-tree/notes.md) |
| 2026-10-29 | [Maximum Depth of Binary Tree](https://leetcode.com/problems/maximum-depth-of-binary-tree/) | LeetCode | Easy | pending | [notes](problems/leetcode/0104-maximum-depth-of-binary-tree/notes.md) |
| 2026-10-29 | [Linked List Cycle II](https://leetcode.com/problems/linked-list-cycle-ii/) | LeetCode | Medium | pending | [notes](problems/leetcode/0142-linked-list-cycle-ii/notes.md) |
| 2026-10-29 | [Reverse Linked List](https://leetcode.com/problems/reverse-linked-list/) | LeetCode | Easy | pending | [notes](problems/leetcode/0206-reverse-linked-list/notes.md) |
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
