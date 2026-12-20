# Working conventions

- Work on a branch and open a pull request into `main`; CI (tests + smoke run) must pass.
- **Same recipe everywhere:** architecture, optimizer, epochs and evaluation are set in `configs/` and never changed per language. A change to a frozen config needs its own PR that says why.
- **No p-hacking:** analyses not listed in `prereg/` are labelled *exploratory*.
- **Never commit raw corpora or checkpoints.** Commit scripts that rebuild them, plus small metadata (CSV/JSON under ~1 MB).
- **Claude outputs never enter training data.**
- Fix every seed; write metrics for each checkpoint to `results/`.
- Define every acronym at first use in docs and paper text.
