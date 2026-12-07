#!/usr/bin/env python3
"""
Cron Stack Installer
====================
Declarative cron installer: your jobs live in a plain-text jobs file, and
this tool installs them into your crontab as one marked block:

    # BEGIN my-stack
    ...jobs...
    # END my-stack

Re-running replaces ONLY that block — everything else in the crontab is
preserved byte-for-byte, and installing twice never duplicates entries.

Usage:
    python3 cron_stack.py --jobs cron-jobs.txt              # dry-run: print the block
    python3 cron_stack.py --jobs cron-jobs.txt --install    # install into crontab
    python3 cron_stack.py --jobs cron-jobs.txt --name ops --install
    python3 cron_stack.py --jobs cron-jobs.txt --crontab-file ./crontab.txt --install

The jobs file is a crontab fragment: schedule lines and comments, exactly
as they should appear between the markers. See cron-jobs.example.txt.
"""

import argparse
import subprocess
import sys
from pathlib import Path


def render_block(jobs_text, name):
    """Wrap jobs text in BEGIN/END markers for stack `name`."""
    body = jobs_text.strip("\n")
    return f"# BEGIN {name}\n{body}\n# END {name}"


def replace_block(existing, block, name):
    """Return `existing` crontab text with the marked block for `name`
    replaced by `block` (or appended if no block exists yet).

    Everything outside the markers is preserved. Raises ValueError on a
    malformed existing block (BEGIN without END, or END before BEGIN).
    """
    begin = f"# BEGIN {name}"
    end = f"# END {name}"
    lines = existing.split("\n")
    try:
        b = next(i for i, ln in enumerate(lines) if ln.strip() == begin)
    except StopIteration:
        b = None
    try:
        e = next(i for i, ln in enumerate(lines) if ln.strip() == end)
    except StopIteration:
        e = None
    if (b is None) != (e is None):
        raise ValueError(f"malformed crontab: only one of '{begin}' / '{end}' present")
    if b is not None and e < b:
        raise ValueError("malformed crontab: END marker appears before BEGIN marker")
    block_lines = block.split("\n")
    if b is None:
        base = existing.rstrip("\n")
        merged = (base + "\n\n" if base else "") + "\n".join(block_lines)
        return merged + "\n"
    return "\n".join(lines[:b] + block_lines + lines[e + 1:])


def read_crontab(from_file=None):
    if from_file:
        p = Path(from_file)
        return p.read_text(encoding="utf-8") if p.exists() else ""
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def write_crontab(text, to_file=None):
    if to_file:
        Path(to_file).write_text(text, encoding="utf-8")
        return True
    r = subprocess.run(["crontab", "-"], input=text, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"crontab install failed: {r.stderr.strip()}")
        return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="Install a declarative cron job block into a crontab.")
    parser.add_argument("--jobs", required=True, help="Jobs file (crontab fragment)")
    parser.add_argument("--name", default="cron-stack", help="Stack name used in the block markers")
    parser.add_argument("--install", action="store_true",
                        help="Actually install (default is a dry-run that only prints)")
    parser.add_argument("--crontab-file",
                        help="Read/write this file instead of the live crontab (for testing)")
    args = parser.parse_args(argv)

    jobs_path = Path(args.jobs)
    if not jobs_path.exists():
        print(f"Jobs file not found: {args.jobs}")
        return 1
    jobs_text = jobs_path.read_text(encoding="utf-8")
    if not jobs_text.strip():
        print("Jobs file is empty — nothing to install.")
        return 1

    block = render_block(jobs_text, args.name)

    if not args.install:
        print("Dry-run — proposed block:")
        print("=" * 50)
        print(block)
        print("=" * 50)
        print("Re-run with --install to apply.")
        return 0

    existing = read_crontab(args.crontab_file)
    try:
        updated = replace_block(existing, block, args.name)
    except ValueError as e:
        print(f"Refusing to install: {e}")
        return 1
    if not write_crontab(updated, args.crontab_file):
        return 1
    print(f"Installed stack '{args.name}' ({len(jobs_text.strip().splitlines())} lines).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
