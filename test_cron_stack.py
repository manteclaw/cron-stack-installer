#!/usr/bin/env python3
"""Self-tests for cron_stack.py — pure text logic, no live crontab touched."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cron_stack as cs

JOBS = "*/30 * * * * /x/health.py\n0 3 * * * /x/backup.py"


def test_render_block():
    block = cs.render_block(JOBS, "ops")
    assert block.startswith("# BEGIN ops\n")
    assert block.endswith("# END ops")
    assert "/x/health.py" in block


def test_replace_appends_when_absent():
    existing = "0 0 * * * /other/job.sh\n"
    out = cs.replace_block(existing, cs.render_block(JOBS, "ops"), "ops")
    assert "/other/job.sh" in out
    assert out.count("# BEGIN ops") == 1


def test_replace_is_idempotent():
    existing = "0 0 * * * /other/job.sh\n"
    block = cs.render_block(JOBS, "ops")
    once = cs.replace_block(existing, block, "ops")
    twice = cs.replace_block(once, block, "ops")
    assert once == twice
    assert twice.count("# BEGIN ops") == 1
    assert twice.count("/x/health.py") == 1


def test_replace_swaps_old_block():
    old = cs.render_block("0 1 * * * /old.py", "ops")
    existing = f"keep me\n{old}\nkeep me too\n"
    out = cs.replace_block(existing, cs.render_block(JOBS, "ops"), "ops")
    assert "/old.py" not in out
    assert "/x/health.py" in out
    assert "keep me\n" in out and "keep me too" in out


def test_replace_rejects_malformed():
    for bad in ("# BEGIN ops\n0 0 * * * /x\n", "# END ops\n"):
        try:
            cs.replace_block(bad, cs.render_block(JOBS, "ops"), "ops")
        except ValueError:
            continue
        raise AssertionError(f"expected ValueError for {bad!r}")


def test_install_into_file_roundtrip():
    with tempfile.TemporaryDirectory() as d:
        jobs = Path(d) / "jobs.txt"
        jobs.write_text(JOBS + "\n")
        crontab = Path(d) / "crontab.txt"
        crontab.write_text("0 0 * * * /other/job.sh\n")
        assert cs.main(["--jobs", str(jobs), "--name", "ops",
                        "--crontab-file", str(crontab), "--install"]) == 0
        text = crontab.read_text()
        assert "# BEGIN ops" in text and "/other/job.sh" in text
        # second install: still exactly one block
        assert cs.main(["--jobs", str(jobs), "--name", "ops",
                        "--crontab-file", str(crontab), "--install"]) == 0
        assert crontab.read_text().count("# BEGIN ops") == 1


def test_dry_run_does_not_write():
    with tempfile.TemporaryDirectory() as d:
        jobs = Path(d) / "jobs.txt"
        jobs.write_text(JOBS + "\n")
        crontab = Path(d) / "crontab.txt"
        crontab.write_text("untouched\n")
        assert cs.main(["--jobs", str(jobs), "--crontab-file", str(crontab)]) == 0
        assert crontab.read_text() == "untouched\n"


def test_wrapper_usage_error():
    wrapper = Path(__file__).parent / "cron-wrapper.sh"
    r = subprocess.run(["bash", str(wrapper)], capture_output=True, text=True)
    assert r.returncode == 2
    assert "usage" in r.stderr


def test_wrapper_runs_python_with_env():
    with tempfile.TemporaryDirectory() as d:
        env = Path(d) / "env"
        env.write_text("GREETING=hello-from-env\n")
        script = Path(d) / "show.py"
        script.write_text("import os; print(os.environ.get('GREETING', 'missing'))\n")
        wrapper = Path(__file__).parent / "cron-wrapper.sh"
        r = subprocess.run(["bash", str(wrapper), str(script)],
                           capture_output=True, text=True,
                           env={"CRON_ENV_FILE": str(env), "PATH": "/usr/bin:/bin"})
        assert r.returncode == 0, r.stderr
        assert "hello-from-env" in r.stdout


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except Exception as e:
            failed += 1
            print(f"FAIL {t.__name__}: {e}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    raise SystemExit(1 if failed else 0)
