# STORAGE_LAYOUT_TASK.md

**For the coding agent (Codex).** Read `AGENTS.md` first, then this file. Do **only** the tasks in Section 3. The steps in Section 4 belong to the human.

**For the human:** put this file in `docs/` of the project, open the project folder in VS Code, and paste this prompt into a new Codex thread:

```text
Read AGENTS.md and docs/STORAGE_LAYOUT_TASK.md completely. Do only the agent tasks A1 to A5
in that file; the human steps are mine. First run `pwd -P` and tell me the real project path.
Do not create the virtual environment, do not run pip, apt, or sudo, and do not write outside
this folder. When finished, report: files created, commands you ran, and anything that needs
human action.
```

---

## 1. Why this task exists

The system drive (`/`) has limited free space (about 13 GB after cleanup), and the ext4 home partition has about 12 GB free. The whole project lives in `~/assistant` on the home partition: the project folder, the virtual environment, the models, and every cache. Nothing large may land on `/`, `/tmp`, or anywhere outside the project folder. The NTFS drive `/mnt/institute-tec` is **not** used for the project.


### Facts
- The project root is **the folder Codex is opened on**. Find its real path with `pwd -P`. Never hardcode `/home/...` or `/mnt/...`.
- The project drive must use a Linux filesystem (ext4 or similar) and must **not** be mounted `noexec`, otherwise the venv cannot run. On this machine the project lives on the ext4 home partition.
- Rough space needed: about **6 to 8 GB** at peak (venv 1.5 to 3 GB, models about 2.5 to 3.5 GB, caches and build files a few GB). The home partition has about 12 GB, so clean caches after installing.

---

## 2. Rules for this task

**Allowed**
- Create folders and files **inside the project folder** (the folder Codex was opened on).
- Run read-only checks: `pwd -P`, `ls`, `df -h`, `findmnt`, `bash -n <script>` (syntax check only).

**Forbidden**
- Creating the virtual environment, running `pip`, `apt`, `sudo`, or downloading anything.
- Writing outside the project folder, including `~`, `/tmp` (for large files), `/mnt`, `/var`, and shell config files such as `~/.bashrc`.
- Creating symlinks that point outside the project.
- Running `scripts/check_storage.sh` or `env.sh` yourself. The human runs them, because they depend on the real machine.
- Editing `AGENTS.md`.

If something fails because of the sandbox, do **not** ask for more permissions. Write it under "Needs human action".

---

## 3. Agent tasks

### A1. Create the folder skeleton

Inside the project root, create these folders if they don't exist: `docs`, `tools`, `tests`, `scripts`, `models`, `logs`, `.cache`. Create nothing else, and put no files in `models/`, `logs/`, or `.cache/`.

### A2. Create `.gitignore`

Create `.gitignore` in the project root with exactly this content:

```text
.venv/
.cache/
models/
logs/
__pycache__/
*.pyc
*.wav
*.log
.env
.pytest_cache/
.ruff_cache/
```

### A3. Create `env.sh`

Create `env.sh` in the project root with exactly this content. It points every cache and temporary folder at the project drive and activates the venv once it exists.

```bash
#!/usr/bin/env bash
# Usage:  source ./env.sh      (run it from the project root, or give its full path)
# Sends pip's cache, the Hugging Face cache and temp files to the project drive
# so the system drive stays free. It also activates the venv when one exists.
# It does NOT set HF_HUB_OFFLINE: set that yourself (HF_HUB_OFFLINE=1) when running the
# assistant, and leave it unset while downloading models.

_ENV_FILE="${BASH_SOURCE[0]:-$0}"
ASSISTANT_ROOT="$(cd -P "$(dirname "$_ENV_FILE")" && pwd -P)"
export ASSISTANT_ROOT

export PIP_CACHE_DIR="$ASSISTANT_ROOT/.cache/pip"
export HF_HOME="$ASSISTANT_ROOT/.cache/huggingface"
export TMPDIR="$ASSISTANT_ROOT/.cache/tmp"
mkdir -p "$PIP_CACHE_DIR" "$HF_HOME" "$TMPDIR"

if [ -f "$ASSISTANT_ROOT/.venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source "$ASSISTANT_ROOT/.venv/bin/activate"
fi

echo "Project root: $ASSISTANT_ROOT"
```

### A4. Create `scripts/check_storage.sh`

Create `scripts/check_storage.sh` with exactly this content. It is **read-only**: it changes nothing and only reports.

```bash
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
```

### A5. Verify and report

1. Run `bash -n env.sh` and `bash -n scripts/check_storage.sh` (syntax check only; nothing runs).
2. Run `pwd -P` and `ls -la` and show the results.
3. Report: the real project path, every file and folder you created, and a "Needs human action" list that points to Section 4 of this file.
4. Remind the human that Section 5 (the storage rules for `AGENTS.md`) must be pasted by the human, because you are not allowed to edit `AGENTS.md`.

### Rules for all future milestones (applies after this task)
- `config.py` must derive every path from `Path(__file__).resolve().parent`. Never use `~`, the current working directory, or absolute `/home/...` or `/mnt/...` paths.
- Models are read from `models/`, logs go to `logs/`. Never use `~/.cache` or the Hugging Face default cache.
- Never write large files to `/tmp`, `~`, or `/var`.

---

## 4. Human steps (after Codex finishes)

Your project path is `~/assistant` (on the ext4 home partition).

**4.1 Check the drive and the scripts**
```bash
cd ~/assistant
chmod +x env.sh scripts/check_storage.sh
source ./env.sh
bash scripts/check_storage.sh
```
Fix every `PROBLEM` line before continuing. (`RESULT: storage layout looks good` is what you want.)

**4.2 Create the virtual environment (always from the real path)**
```bash
cd -P ~/assistant
python3 -m venv .venv
source ./env.sh          # run again: this time it activates the venv
which python             # must end with assistant/.venv/bin/python, inside your home folder
pip install --upgrade pip
```

**4.3 Install the Python packages** (Phase 1, Section 2.8 of `SETUP_PLAYBOOK.md`)
```bash
pip install llama-cpp-python faster-whisper sounddevice numpy webrtcvad-wheels \
  openwakeword piper-tts "huggingface_hub[cli]" pytest ruff pip-audit
```
The compile step needs several GB of temporary space; `TMPDIR` now points inside the project, so it stays on the project partition.

**4.4 Download the models** (Phase 3, Section 4.1 of the playbook). Run from the project root so `--local-dir models` lands in the right place:
```bash
cd -P ~/assistant
huggingface-cli download Qwen/Qwen2.5-3B-Instruct-GGUF qwen2.5-3b-instruct-q4_k_m.gguf --local-dir models
# ...then the Whisper, Piper and wake-word downloads from the playbook
```

**4.5 Reclaim temporary space and confirm**
```bash
rm -rf .cache/tmp/*
pip cache purge
bash scripts/check_storage.sh
df -h /
```
`df -h /` should show the system drive has not shrunk.

**4.6 Paste the storage rules into `AGENTS.md`** (Section 5 below), then commit:
```bash
git init
git add -A
git commit -m "Storage layout: project on the ext4 home partition"
```

**4.7 Things that still use the system drive** (cannot be moved by this task)
- apt packages (about 0.5 to 1 GB), Brave, and any Docker images in `/var/lib/docker`.
- A VirtualBox VM, if you build one: its disk files can live on the NTFS drive (`VBoxManage setproperty machinefolder /mnt/institute-tec/vms`); VM disks work fine there.

---

## 5. Storage rules to paste into `AGENTS.md` (the human does this)

Append this block to `AGENTS.md`, under Section 3.1:

```markdown
### 3.2 Storage rules (the project lives on the ext4 home partition)

- The project root is the folder you were opened in. Resolve it with `pwd -P`; never hardcode `/home/...` or `/mnt/...` paths.
- Never write outside the project folder. Caches live in `.cache/` (set by `env.sh`), models in `models/`, logs in `logs/`.
- Code must derive its paths from `Path(__file__).resolve().parent` (see `config.py`), never from `~` or the current directory.
- Never create large files in `/tmp`, `~`, or `/var`.
- Never create symlinks that point outside the project.
- The project layout also includes `scripts/` and `.cache/` (git-ignored).
```

---

## 6. Definition of done

- [ ] Folders `docs tools tests scripts models logs .cache` exist
- [ ] `.gitignore`, `env.sh`, and `scripts/check_storage.sh` exist with the exact contents above
- [ ] Both scripts pass `bash -n`
- [ ] Codex reported the real project path and a "Needs human action" list
- [ ] Human ran `bash scripts/check_storage.sh` and got `RESULT: storage layout looks good`
- [ ] The venv's `which python` points inside the project drive
- [ ] The storage rules are pasted into `AGENTS.md`
