# Mac Mini logs

What the Mac Mini's two self-hosted runners (`mac-mini-scdg` and `mac-mini-scdg-2`) ran between 21 December 2026 and
1 January 2027: 67 jobs, 65 successful. The two failures are early `un-pilot` set-up attempts.

- `jobs.csv`: one row per job, with start and finish times (UTC), runner, result, commit, log file and GitHub link.
- `jobs/`: the GitHub Actions log of each job, saved because GitHub deletes them after 90 days. Terminal colours are
  removed. Where a per-verse list matched the run's `curve.jsonl` in `results/` exactly, it is replaced by a pointer to it.
- `runner-service/`: when each runner connected, and when each job started and finished.

The runners' raw diagnostic logs (`_diag/`) are not here, because they hold machine details that do not belong in a
public repository. Benchmarks from the Mac are in `results/bench/`, and the UN slice manifest is in `results/un/`.
`scripts/mac/README.md` describes the set-up.
