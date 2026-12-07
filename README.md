# cron-stack-installer

Declarative cron management: your jobs live in a plain-text file, and this
tool installs them into your crontab as **one marked block**:

```
# BEGIN my-stack
...your jobs...
# END my-stack
```

Re-running replaces only that block. Everything else in the crontab is
preserved, and installing twice never duplicates entries — so the jobs file
is the source of truth and the crontab is just where it lands.

## Contents

- `cron_stack.py` — the installer (Python 3.9+, standard library only).
- `cron-wrapper.sh` — a generic wrapper that loads an env file before
  running a script, for jobs that need API keys or config cron doesn't have.
- `cron-jobs.example.txt` — an example jobs file.

## Usage

```bash
# Dry-run: print the block that would be installed
python3 cron_stack.py --jobs cron-jobs.txt

# Install it (stack name defaults to "cron-stack")
python3 cron_stack.py --jobs cron-jobs.txt --name ops --install

# Test against a file instead of the live crontab
python3 cron_stack.py --jobs cron-jobs.txt --crontab-file ./crontab.txt --install
```

The jobs file is a crontab fragment — schedule lines and comments, exactly
as they should appear between the markers:

```
*/30 * * * * /path/to/scripts/health-check.py >> /path/to/logs/health.log 2>&1
0 3 * * * /path/to/scripts/backup.py >> /path/to/logs/backup.log 2>&1
```

## The wrapper

Cron starts jobs with an almost-empty environment. Point a job at the
wrapper and it loads your variables first, then runs the script with the
right interpreter (`.py` → python3, `.sh` → bash, otherwise by shebang):

```
0 * * * * /path/to/cron-wrapper.sh /path/to/scripts/job.py
```

Env file location, first match wins: `$CRON_ENV_FILE`, `./.env` next to the
wrapper, `$HOME/.cron-env`. The file is a plain `KEY=value` list — the
wrapper exports whatever it defines; no key names are hardcoded.

## Safety properties

- **Block-scoped edits** — only the region between your stack's markers is
  ever replaced; unrelated crontab entries are preserved byte-for-byte.
- **Idempotent** — installing the same jobs file twice yields the same
  crontab.
- **Refuses malformed state** — a lone BEGIN or END marker in the existing
  crontab aborts the install instead of guessing.
- **Dry-run by default** — nothing changes without `--install`.

## Limits

- One block per stack name; use different `--name` values for independent
  stacks.
- Targets the current user's crontab (`crontab -l` / `crontab -`); system
  crontabs and systemd timers are out of scope.
- The jobs file is trusted input — it is installed verbatim, so review it
  like any other crontab.

## Tests

```bash
python3 test_cron_stack.py   # offline; never touches the live crontab
```

## License

MIT — see `LICENSE`.
