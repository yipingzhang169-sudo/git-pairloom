# Reading a Pairloom result

### Count file generations

Read the last `--window` commits in first-parent order, oldest first. A merge contributes the diff from its first parent. A root snapshot establishes identities without voting. A rename detected by Git at a 50% similarity threshold keeps its identity. A copy or re-created path starts another generation. A delete removes that generation from future recommendations. These identity updates apply even in an excluded bulk commit.

For an eligible commit, count each touched generation once, including single-file changes. Count every unordered pair once. Git submodule changes are excluded. The parser consumes [NUL-delimited status fields](https://git-scm.com/docs/git-diff-tree) by role to preserve paths containing tabs, newlines and non-UTF-8 bytes. See [Git log](https://git-scm.com/docs/git-log) for the first-parent walk.

### Rank a direction

For an edited file A and a candidate B let `n` count commits touching A, `m` those touching B, `j` those touching both, and `N` all eligible commits. Write `p = j/n` and `z = 1.281551565545`.

```text
lower = (p + z²/(2n) − z √((p(1−p) + z²/(4n))/n)) / (1 + z²/n)
score(A → B) = lower − m/N
```

This uses a one-sided Wilson lower bound as a small-sample penalty. Commits are dependent observations. The ranking does not claim a calibrated probability or statistical significance. Exclude pairs with `j < min_joint`, non-positive scores, retired paths and already visible paths. Keep the best A per B, breaking ties by joint count and then path. Ordered results contain up to three recent co-edits, three recent A-only edits and a strip of up to 48 commits. Each strip mask uses bit 0 for A and bit 1 for B.

The learner uses O(sum of squared eligible commit sizes) pair updates. Memory scales with observed edges and the retained history window. The default size cap bounds the pair expansion to 153 updates per eligible commit.

### Test by hiding one file

The evaluation tail is counted in first-parent commits, before filtering. For each eligible commit with two or more paths and only ordinary modifications, hide each path in turn. Rank the remaining paths' companions **before** observing that commit. Compare with the top-k most frequently edited live paths excluding visible inputs. The target may be unseen. Such trials count too. Only after all trials on a commit do the learners see its edits.

- `hits / trials` measures top-k recovery.
- `frequent_hits / trials` uses the same targets with the frequency baseline.
- `offered / trials` measures how often at least one suggestion was available.

For repositories with mainly single-file commits or wide changes, a small or empty evaluation is expected. A recovered path says nothing about whether a developer would actually have forgotten it.
