#!/usr/bin/env bash
# Read-only storage check. Safe to run at any time. It changes nothing.
set -u
ROOT="$(cd -P "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
WARN=0
say() { printf '%s\n' "$*"; }
bad() { printf 'PROBLEM: %s\n' "$*"; WARN=1; }
ok()  { printf 'ok: %s\n' "$*"; }

say "Project root (real path): $ROOT"
if [ -L "$HOME/assistant" ]; then
  say "Note: ~/assistant is a symlink to $(readlink -f "$HOME/assistant")"
fi

FSTYPE="$(findmnt -no FSTYPE -T "$ROOT" 2>/dev/null || echo unknown)"
OPTS="$(findmnt -no OPTIONS -T "$ROOT" 2>/dev/null || echo unknown)"
MNT="$(findmnt -no TARGET -T "$ROOT" 2>/dev/null || echo unknown)"
say "Mount point: $MNT    Filesystem: $FSTYPE"

case "$FSTYPE" in
  ntfs|ntfs3|fuseblk|exfat|vfat|msdos)
    bad "filesystem '$FSTYPE' has no Linux permissions or symlinks; the venv and chmod 700 will break" ;;
  unknown)
    bad "could not detect the filesystem" ;;
  *)
    ok "filesystem '$FSTYPE' is a Linux filesystem" ;;
esac

case ",$OPTS," in
  *,noexec,*) bad "the drive is mounted noexec; programs (including the venv's python) cannot run from it" ;;
  *)          ok "the drive allows running programs (no noexec)" ;;
esac

if [ -w "$ROOT" ]; then ok "project folder is writable"; else bad "project folder is not writable by you"; fi

FREE_GB=$(df -Pk "$ROOT" | awk 'NR==2 {printf "%d", $4/1024/1024}')
if [ "$FREE_GB" -ge 8 ]; then
  ok "free space on the project drive: ${FREE_GB} GB"
elif [ "$FREE_GB" -ge 4 ]; then
  say "Note: ${FREE_GB} GB free on the project drive. Fine once things are installed, tight for a fresh install (clean caches: pip cache purge, rm -rf .cache/tmp/*)"
else
  bad "only ${FREE_GB} GB free on the project drive (at least 4 GB needed)"
fi

ROOT_FREE_GB=$(df -Pk / | awk 'NR==2 {printf "%d", $4/1024/1024}')
say "Free space on / (system drive): ${ROOT_FREE_GB} GB"
if [ "$ROOT_FREE_GB" -lt 3 ]; then
  say "Warning: / is nearly full. Free space before installing system packages (sudo apt clean)."
fi

say ""
say "Environment (these should point inside the project after: source ./env.sh)"
for v in PIP_CACHE_DIR HF_HOME TMPDIR; do
  val="${!v:-<not set>}"
  case "$val" in
    "$ROOT"/*) ok "$v=$val" ;;
    *)         bad "$v=$val  (not inside the project; run: source ./env.sh)" ;;
  esac
done

if [ -n "${VIRTUAL_ENV:-}" ]; then
  case "$VIRTUAL_ENV" in
    "$ROOT"/*) ok "active venv is inside the project: $VIRTUAL_ENV" ;;
    *)         bad "active venv is somewhere else: $VIRTUAL_ENV" ;;
  esac
else
  say "No venv active (fine before you create it)"
fi

say ""
say "Sizes inside the project:"
for d in .venv models .cache logs; do
  if [ -e "$ROOT/$d" ]; then du -sh "$ROOT/$d" 2>/dev/null; fi
done

say ""
if [ "$WARN" -eq 0 ]; then
  say "RESULT: storage layout looks good"
else
  say "RESULT: fix the PROBLEM lines above first"
  exit 1
fi
