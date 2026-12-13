# ENVIRONMENT_TASK.md

**For the coding agent (Codex).** Read `AGENTS.md` first, then this file. Do **only** the tasks in Section 3. The steps in Section 4 belong to the human.

**Prerequisite (human, before starting Codex):** the project folder is `~/assistant` on the new ext4 home partition. Confirm with `findmnt -no FSTYPE,OPTIONS -T ~/assistant`: it must print `ext4`, and the options must not contain `noexec`. (The NTFS drive `/mnt/institute-tec` is not used for the project; see playbook Section 0.2.)

**For the human:** put this file in `docs/` of the project (next to `STORAGE_LAYOUT_TASK.md`), open the project folder in VS Code, and paste this prompt into a new Codex thread:

```text
Read AGENTS.md, docs/STORAGE_LAYOUT_TASK.md and docs/ENVIRONMENT_TASK.md completely.
First complete the storage tasks A1 to A5 if they are not already done, then the
environment tasks E1 to E5 in docs/ENVIRONMENT_TASK.md. Do nothing else: no milestones and
no application code. Do not create the virtual environment; do not run pip, apt, sudo, or
any script you create; do not write outside this folder. First run `pwd -P` and tell me the
real project path. When finished, report: files created, commands you ran, and anything that
needs human action.
```

---

## 1. Why this task exists

The plan was written for a generic Ubuntu machine. The numbers below were measured on **this** machine and change several decisions. This task records the facts, builds read-only helper scripts that check them, and writes the decisions down so every later milestone follows them.

### Measured facts

| Item | Value |
|---|---|
| OS | Ubuntu 26.04.1 LTS, x86_64 |
| Desktop session | **Wayland only** (GNOME 50; there is no Xorg session) |
| Python (system) | 3.14.4 |
| RAM | 7.0 GiB total. At the time of measurement: 4.6 used, 2.4 available |
| Swap | 6.0 GiB (1.8 used) |
| CPU | 12 logical CPUs (`nproc`); physical core count not yet measured |
| System drive `/` | `/dev/nvme1n1p4`, 41 GB. Measured at 96% full (1.8 GB free); after the human's cleanup it has **about 13 GB free** |
| Project partition | New ext4 partition holding `/home`, about 12 GB free when measured. The NTFS drive `/mnt/institute-tec` (196 GB, 69 GB free, `fuseblk`) is **not** used for the project |
|
| `/tmp` | `tmpfs`, 3.5 GB, **RAM-backed** |
| Docker data | Loop device `/dev/loop26` at `/var/lib/docker` (49 GB, 6.7 GB used). Do not touch |
| Project folder | `~/assistant` (**no spaces allowed**) |

### What this changes
1. The system drive was almost full and now has about 13 GB free. That is enough for the system (`apt`) packages. The project (venv, models, caches) lives on the ext4 home partition, which has only about 12 GB free, so space there is limited too: keep the package list small, install packages only after a space check, and clear caches after installing.
2. RAM is tight, so memory use must stay low and model choices need a smaller fallback.
3. Wayland-only means no window or tab control tools.
4. Python 3.14 is very new, so every dependency needs a compatibility check and the code must also run on Python 3.12 (the fallback).
5. `/tmp` is RAM-backed, so large temporary files must never go there.
6. The project path must not contain spaces, and the folder must be named `assistant`.
7. The home partition has about 12 GB free. Expect roughly 6 to 8 GB at peak for the venv, models, and caches, so clean up after installing (`pip cache purge`, `rm -rf .cache/tmp/*`) and treat the 1.5B fallback model as optional.


---

## 2. Rules for this task

**Allowed**
- Create files and folders **inside the project folder only**.
- Run read-only commands: `pwd -P`, `ls`, `bash -n <script>` (syntax check only).

**Forbidden**
- Creating the virtual environment, running `pip`, `apt`, `sudo`, or downloading anything.
- **Running** `scripts/preflight.sh`, `scripts/install_system_packages.sh`, `scripts/check_storage.sh`, or `env.sh`. The human runs them on the real machine.
- Writing outside the project folder (including `~`, `/tmp`, `/mnt` elsewhere, `/var`, shell config files).
- Editing `AGENTS.md`.
- Writing application code (`config.py`, `brain.py`, tools, and so on). Those belong to milestones M0 to M7.

If something fails because of the sandbox, do **not** ask for more permissions. Write it under "Needs human action".

---

## 3. Agent tasks

### E1. Create `docs/ENVIRONMENT.md`

Create it with exactly this content:

```markdown
# ENVIRONMENT.md

Facts about the development machine and the rules they imply. The "Measured by the human" table is filled in after running `scripts/preflight.sh`.

## Facts

| Item | Value |
|---|---|
| OS | Ubuntu 26.04.1 LTS, x86_64 |
| Desktop session | Wayland only (no Xorg session exists) |
| System Python | 3.14.4 |
| RAM | 7.0 GiB total (2.4 GiB available when measured, with the desktop running) |
| Swap | 6.0 GiB |
| CPU | 12 logical CPUs |
| System drive `/` | 41 GB; was 96% full (1.8 GB free), now about 13 GB free after cleanup |
| Project partition | New ext4 home partition, about 12 GB free when measured. The NTFS drive `/mnt/institute-tec` is not used for the project |
| `/tmp` | tmpfs (RAM-backed), 3.5 GB |
| Docker | Data lives on a loop device at `/var/lib/docker`; not used by this project |
| Project root | `~/assistant` |

## Measured by the human (fill in after running `scripts/preflight.sh`)

| Item | Value |
|---|---|
| Physical CPU cores | |
| Project drive filesystem type | ext4 (home partition); confirm with the preflight |
| Project drive mounted noexec? | |
| Free space on `/` after cleanup | About 13 GB (reported by the human); confirm with the preflight |
| Python 3.14 wheel check result (`pip install --dry-run --only-binary=:all: ...`) | |
| Model tier chosen (3B or 1.5B) | |

## Rules implied by these facts

1. **System drive:** nothing large is ever written to `/`. System packages come only from `scripts/install_system_packages.sh`, which checks free space first. Before any `apt upgrade`, preview its size with `apt-get -s upgrade | tail -3` and make sure it fits comfortably in the free space.
2. **Memory:** the whole assistant should stay under about 3 GB resident. Load each model once, keep audio buffers short, and use lazy imports so tests do not load models.
3. **Wayland:** no window or tab control. Do not use or add `xdotool`, `wmctrl`, or `ydotool`.
4. **Python:** code must run on Python 3.12 and 3.14. Do not use syntax or standard-library features specific to one version. Every new dependency must be checked for a Python 3.14 build by the human before it is installed.
5. **Temp files:** `/tmp` is RAM-backed. Use `TMPDIR` (set by `env.sh` to `.cache/tmp`) for anything temporary. Audio is never written to disk.
6. **Threads:** use the physical core count (`N_THREADS` in `config.py`), not the logical CPU count.
7. **Paths:** the project root has no spaces and is the folder named `assistant`. Never hardcode it.
8. **Docker:** unrelated to this project. Do not use it at runtime. Stop unneeded containers while testing models.
9. **Home partition space:** about 12 GB free. After installs run `pip cache purge` and `rm -rf .cache/tmp/*`. The 1.5B model is optional.
```

### E2. Create `scripts/preflight.sh`

Create it with exactly this content. It is **read-only**.

```bash
#!/usr/bin/env bash
# Read-only environment report for the assistant project. It changes nothing.
# Run:  bash scripts/preflight.sh
set -u
ROOT="$(cd -P "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
FAILS=0
WARNS=0
ok()    { printf '[ OK ] %s\n' "$*"; }
warn()  { printf '[WARN] %s\n' "$*"; WARNS=$((WARNS + 1)); }
fail()  { printf '[FAIL] %s\n' "$*"; FAILS=$((FAILS + 1)); }
info()  { printf '       %s\n' "$*"; }
title() { printf '\n== %s ==\n' "$*"; }

title "System"
OS="$(. /etc/os-release 2>/dev/null && echo "${PRETTY_NAME:-unknown}")"
info "OS: $OS"
info "Architecture: $(uname -m)"
SESSION="${XDG_SESSION_TYPE:-unknown}"
info "Session type: $SESSION"
if [ "$SESSION" = "wayland" ]; then
  info "Wayland: window and tab control tools are not part of this project"
fi

title "Project folder"
info "Real path: $ROOT"
case "$ROOT" in
  *" "*) fail "the project path contains a space; rename the folder (for example to 'assistant')" ;;
  *)     ok "no spaces in the project path" ;;
esac
if [ "$(basename "$ROOT")" != "assistant" ]; then
  warn "the folder is not named 'assistant'; the hotkey script looks for 'assistant/main.py' in the process path"
fi
FSTYPE="$(findmnt -no FSTYPE -T "$ROOT" 2>/dev/null || echo unknown)"
OPTS="$(findmnt -no OPTIONS -T "$ROOT" 2>/dev/null || echo unknown)"
info "Filesystem: $FSTYPE"
case "$FSTYPE" in
  ntfs|ntfs3|fuseblk|exfat|vfat|msdos)
    fail "filesystem '$FSTYPE' has no Linux permissions or symlinks; a venv will break here" ;;
  unknown) warn "could not detect the filesystem type" ;;
  *)       ok "filesystem '$FSTYPE' is a Linux filesystem" ;;
esac
case ",$OPTS," in
  *,noexec,*) fail "the project drive is mounted noexec; programs cannot run from it" ;;
  *)          ok "no noexec on the project drive" ;;
esac
FREE_GB=$(df -Pk "$ROOT" | awk 'NR==2 {printf "%d", $4/1024/1024}')
if [ "$FREE_GB" -ge 8 ]; then
  ok "free space on the project drive: ${FREE_GB} GB"
elif [ "$FREE_GB" -ge 4 ]; then
  warn "${FREE_GB} GB free on the project drive: tight for a fresh install; clean caches afterwards (pip cache purge, rm -rf .cache/tmp/*)"
else
  fail "only ${FREE_GB} GB free on the project drive (at least 4 GB needed)"
fi

title "System drive (/)"
ROOT_FREE_MB=$(df -Pm / | awk 'NR==2 {print $4}')
info "Free on /: ${ROOT_FREE_MB} MB"
if [ "$ROOT_FREE_MB" -lt 500 ]; then
  fail "/ has under 500 MB free; free space before running any apt command"
elif [ "$ROOT_FREE_MB" -lt 3000 ]; then
  warn "/ has under 3 GB free; use scripts/install_system_packages.sh (it checks space first) and preview 'apt upgrade' before running it"
else
  ok "/ has enough free space"
fi

title "Memory"
MEM_TOTAL_MIB=$(awk '/^MemTotal:/ {printf "%d", $2/1024}' /proc/meminfo)
MEM_AVAIL_MIB=$(awk '/^MemAvailable:/ {printf "%d", $2/1024}' /proc/meminfo)
SWAP_TOTAL_MIB=$(awk '/^SwapTotal:/ {printf "%d", $2/1024}' /proc/meminfo)
info "RAM total: ${MEM_TOTAL_MIB} MiB   available now: ${MEM_AVAIL_MIB} MiB   swap: ${SWAP_TOTAL_MIB} MiB"
if [ "$MEM_AVAIL_MIB" -lt 2500 ]; then
  warn "less than 2.5 GiB available: close heavy apps before loading models, or use the 1.5B model"
else
  ok "enough memory available right now"
fi
TMP_FS="$(findmnt -no FSTYPE -T /tmp 2>/dev/null || echo unknown)"
if [ "$TMP_FS" = "tmpfs" ]; then
  info "/tmp is RAM-backed (tmpfs); this project sends temp files to .cache/tmp instead"
fi

title "CPU"
LOGICAL=$(nproc)
PHYSICAL=$(lscpu -p=CORE,SOCKET 2>/dev/null | grep -v '^#' | sort -u | wc -l)
if [ "$PHYSICAL" -lt 1 ]; then PHYSICAL=$((LOGICAL / 2)); fi
info "Logical CPUs: $LOGICAL    Physical cores: $PHYSICAL"
info "Recommended N_THREADS for the model: $PHYSICAL"

title "Python"
if command -v python3 >/dev/null 2>&1; then
  PYV="$(python3 -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])')"
  PYMINOR="$(python3 -c 'import sys; print(sys.version_info[1])')"
  info "python3: $PYV"
  if [ "$PYMINOR" -ge 14 ]; then
    warn "Python 3.14: some packages may lack ready-made builds; see docs/DECISIONS.md (fallback: Python 3.12)"
  elif [ "$PYMINOR" -lt 10 ]; then
    fail "Python 3.10 or newer is required"
  else
    ok "Python version is fine"
  fi
else
  fail "python3 not found"
fi
if [ -n "${VIRTUAL_ENV:-}" ]; then info "Active venv: $VIRTUAL_ENV"; else info "No venv active"; fi
if command -v uv >/dev/null 2>&1; then
  info "uv is installed"
else
  info "uv is not installed (only needed if you fall back to Python 3.12)"
fi

title "Required commands"
for c in git gcc g++ make cmake curl arecord aplay pactl playerctl brightnessctl zenity \
         notify-send systemd-run loginctl iptables ip6tables tcpdump smartctl; do
  if command -v "$c" >/dev/null 2>&1; then
    ok "$c"
  else
    warn "$c is missing (run scripts/install_system_packages.sh)"
  fi
done
if command -v brave-browser >/dev/null 2>&1; then
  ok "brave-browser"
else
  warn "brave-browser not found (install Brave, or tell the agent the real command)"
fi

title "Audio"
if command -v arecord >/dev/null 2>&1 && arecord -l 2>/dev/null | grep -q '^card'; then
  ok "a capture device was found"
else
  warn "no microphone found by 'arecord -l'"
fi

title "Security setup status (informational)"
if getent group noinet >/dev/null; then
  ok "group 'noinet' exists"
else
  info "group 'noinet' is not created yet (done in the OS-level phase)"
fi

printf '\nSummary: %d failure(s), %d warning(s)\n' "$FAILS" "$WARNS"
[ "$FAILS" -eq 0 ]
```

### E3. Create `scripts/install_system_packages.sh`

Create it with exactly this content. The human runs it (it uses `sudo`); the agent must not.

```bash
#!/usr/bin/env bash
# Installs the system packages this project needs, after checking free space on /.
# The HUMAN runs this (it uses sudo). The coding agent must never run it.
# Run "sudo apt update" first so the package lists are current.
#   bash scripts/install_system_packages.sh --check    only report, install nothing
#   bash scripts/install_system_packages.sh            check, ask, then install
set -euo pipefail

PACKAGES=(
  python3-venv git build-essential cmake
  libportaudio2 alsa-utils
  playerctl brightnessctl pulseaudio-utils
  smartmontools curl zenity libnotify-bin
  tcpdump iptables
)
MARGIN_MB=600          # keep at least this much free on / after installing
CHECK_ONLY=0
if [ "${1:-}" = "--check" ]; then CHECK_ONLY=1; fi

# 1. Keep only the packages this Ubuntu release knows about.
AVAILABLE=()
for p in "${PACKAGES[@]}"; do
  if apt-cache show "$p" >/dev/null 2>&1; then
    AVAILABLE+=("$p")
  else
    echo "Skipping unknown package: $p"
  fi
done
if [ "${#AVAILABLE[@]}" -eq 0 ]; then
  echo "No known packages to install (run 'sudo apt update' and try again)."
  exit 1
fi

# 2. Simulate the install (this changes nothing and needs no root).
SIM="$(apt-get -s install -y "${AVAILABLE[@]}" 2>&1 || true)"

to_mb() {   # usage: to_mb 98.5 MB   (understands B, kB, MB, GB)
  awk -v v="${1//,/}" -v u="$2" 'BEGIN {
    if (u == "kB") printf "%d", v / 1024;
    else if (u == "MB") printf "%d", v;
    else if (u == "GB") printf "%d", v * 1024;
    else printf "%d", v / 1048576 }'
}

ADD_NUM="$(printf '%s\n' "$SIM" | sed -nE 's/.*operation, ([0-9.,]+) ([kMG]?B) of additional disk space will be used.*/\1/p' | head -1)"
ADD_UNIT="$(printf '%s\n' "$SIM" | sed -nE 's/.*operation, ([0-9.,]+) ([kMG]?B) of additional disk space will be used.*/\2/p' | head -1)"
GET_NUM="$(printf '%s\n' "$SIM" | sed -nE 's/^Need to get ([0-9.,]+) ([kMG]?B).*/\1/p' | head -1)"
GET_UNIT="$(printf '%s\n' "$SIM" | sed -nE 's/^Need to get ([0-9.,]+) ([kMG]?B).*/\2/p' | head -1)"

ADD_MB=0
GET_MB=0
if [ -n "$ADD_NUM" ]; then ADD_MB="$(to_mb "$ADD_NUM" "$ADD_UNIT")"; fi
if [ -n "$GET_NUM" ]; then GET_MB="$(to_mb "$GET_NUM" "$GET_UNIT")"; fi

if [ -z "$ADD_NUM" ] && [ -z "$GET_NUM" ]; then
  echo "Nothing new to install: the packages are already present."
  exit 0
fi

# 3. Compare with the free space on /.
FREE_MB="$(df -Pm / | awk 'NR==2 {print $4}')"
NEED_MB=$(( ADD_MB + GET_MB + MARGIN_MB ))
echo "Packages:  ${AVAILABLE[*]}"
echo "Download:  ~${GET_MB} MB    Installed size: ~${ADD_MB} MB    Safety margin: ${MARGIN_MB} MB"
echo "Free on /: ${FREE_MB} MB    Needed: ~${NEED_MB} MB"
if [ "$FREE_MB" -lt "$NEED_MB" ]; then
  echo "NOT ENOUGH SPACE on /. Free about $(( NEED_MB - FREE_MB )) MB first:"
  echo "  sudo apt clean; sudo apt autoremove -y; sudo journalctl --vacuum-size=200M"
  exit 1
fi
echo "Space check passed."
if [ "$CHECK_ONLY" -eq 1 ]; then exit 0; fi

# 4. Ask, install, then remove the downloaded archives to give the space back.
read -r -p "Install these packages now? [y/N] " ANS
case "$ANS" in
  y|Y|yes|YES) ;;
  *) echo "Cancelled."; exit 0 ;;
esac
sudo apt-get install -y "${AVAILABLE[@]}"
sudo apt-get clean
df -h /
```

### E4. Create `requirements.in`, `requirements-dev.in`, and `docs/DECISIONS.md`

**`requirements.in`** (exactly):

```text
# Top-level runtime dependencies. Exact versions and hashes are generated later with
#   pip-compile --generate-hashes requirements.in -o requirements.txt
# Python 3.14 note: before installing, the human checks each package has a usable build:
#   pip install --dry-run --only-binary=:all: <package>
# llama-cpp-python compiles from source; build it with CMAKE_BUILD_PARALLEL_LEVEL=2
llama-cpp-python
faster-whisper
sounddevice
numpy
webrtcvad-wheels
openwakeword
piper-tts
```

**`requirements-dev.in`** (exactly):

```text
# Tools used while developing; not needed at runtime.
pytest
ruff
pip-audit
pip-tools
huggingface_hub[cli]
```

**`docs/DECISIONS.md`** (exactly):

```markdown
# DECISIONS.md

Design decisions that follow from the measured machine (see `docs/ENVIRONMENT.md`).

| # | Decision | Reason |
|---|---|---|
| D1 | Project lives at `~/assistant` on the ext4 home partition (no spaces) | The project needs a real Linux filesystem (the NTFS drive cannot safely hold a venv); spaces break shebangs, systemd units, and shell scripts; the hotkey script matches `assistant/main.py` |
|
| D2 | No window or tab control (no `xdotool`, `wmctrl`, `ydotool`) | The desktop is Wayland-only; the workarounds need powerful input-injection rights |
| D3 | Default model: Qwen2.5-3B-Instruct Q4_K_M, loaded with mmap. Fallback: Qwen2.5-1.5B-Instruct Q4_K_M, selected by `MODEL_TIER` in `config.py` | Weights are file-backed pages, so they can be evicted under memory pressure; the 1.5B model is the fallback if the machine swaps heavily |
| D4 | Speech-to-text: faster-whisper `base.en`, `int8`, 4 CPU threads | Small and fast enough on CPU |
| D5 | Code must run on Python 3.12 and 3.14. Fallback: Python 3.12 installed with `uv` | Python 3.14 is new and some packages may lack builds |
| D6 | System packages are limited to the list in `scripts/install_system_packages.sh` (no ffmpeg, sox, portaudio19-dev, gnome-screenshot, wmctrl, or xdotool) | Keeps headroom on the system drive; these are not needed with the chosen design |
| D7 | Risky actions are confirmed with a `zenity` dialog | Works on Wayland; resists audio spoofing |
| D8 | `llama-cpp-python` is built with `CMAKE_BUILD_PARALLEL_LEVEL=2` | Twelve parallel compile jobs could exhaust RAM |
| D9 | `TMPDIR`, `PIP_CACHE_DIR`, and `HF_HOME` point inside the project (`env.sh`) | `/tmp` is RAM-backed and `/` has limited free space |
| D10 | The systemd service uses `MemoryMax=3500M` (set during the OS-level phase) | Protects the desktop on a 7 GiB machine |
| D11 | The NTFS drive `/mnt/institute-tec` is not used for the project (it may hold backups or VM disks only) | NTFS has no real Linux permissions, unreliable executable bits and symlinks for a venv, and slow small-file access |
|
```

### E5. Verify and report

1. Run `bash -n scripts/preflight.sh` and `bash -n scripts/install_system_packages.sh` (syntax checks only; nothing runs).
2. Run `ls -la . docs scripts` and show the output.
3. Report: the real project path, every file you created, and a "Needs human action" list that points to Section 4 of this file.
4. Remind the human that Section 5 (rules to paste into `AGENTS.md`) must be pasted by the human, because you are not allowed to edit `AGENTS.md`.

---

## 4. Human steps (after Codex finishes)

Use your real project path (`~/assistant`).

**4.1 Make the scripts executable and run the preflight**
```bash
cd ~/assistant
chmod +x env.sh scripts/*.sh
bash scripts/preflight.sh
```
Read every `[FAIL]` and `[WARN]`. Send the whole output to me (or paste it into a Codex chat if you want it analyzed). A `[FAIL]` about the filesystem type or `noexec` means the project drive needs a different setup before the venv.

**4.2 Free space on `/` (if the preflight warned about it)**
```bash
sudo apt clean
sudo apt autoremove -y
sudo journalctl --vacuum-size=200M
df -h /
```
With about 13 GB free you can usually skip this step. Before any `sudo apt upgrade`, preview its size with `apt-get -s upgrade | tail -3` and compare it with the free space.

**4.3 Install the system packages safely**
```bash
sudo apt update
bash scripts/install_system_packages.sh --check
```
If it says `Space check passed.`, run it for real:
```bash
bash scripts/install_system_packages.sh
```
If it says `NOT ENOUGH SPACE`, free more space first.

**4.4 Record the measured values.** Open `docs/ENVIRONMENT.md` and fill in the "Measured by the human" table from the preflight output (physical cores, filesystem type, `noexec`, free space on `/`).

**4.5 Check the Python packages for Python 3.14** (after you create the venv with `source ./env.sh`, see `STORAGE_LAYOUT_TASK.md` Section 4):
```bash
pip install --dry-run --only-binary=:all: faster-whisper openwakeword piper-tts webrtcvad-wheels sounddevice numpy
```
Write the result in `docs/ENVIRONMENT.md`. If any package has no build for 3.14, tell me which one: we switch the project to Python 3.12 (installed with `uv`, kept on the project drive) before installing anything.

**4.6 Install the Python packages in small groups**
```bash
CMAKE_BUILD_PARALLEL_LEVEL=2 pip install llama-cpp-python
pip install numpy sounddevice faster-whisper
pip install webrtcvad-wheels openwakeword piper-tts
pip install -r requirements-dev.in   # development tools (pytest, ruff, ...)
```
Installing in groups makes a failure easy to locate.

**4.7 Paste the environment rules into `AGENTS.md`** (Section 5), then commit:
```bash
git add -A
git commit -m "Environment baseline: docs, preflight, safe package install"
```

---

## 5. Environment rules to paste into `AGENTS.md` (the human does this)

Append this block to `AGENTS.md`, under the storage rules (Section 3.2):

```markdown
### 3.3 Environment rules (this machine)

- The desktop is Ubuntu 26.04 on Wayland. Never build or call window or tab control (`xdotool`, `wmctrl`, `ydotool`).
- Memory is limited (about 7 GiB total, often under 3 GiB free). Keep resident memory low, load each model once, import heavy libraries lazily so tests never load models, and never keep audio buffers around.
- Code must run on both Python 3.12 and 3.14. Do not use version-specific syntax or standard-library features. Before proposing a new dependency, state whether it has a CPython 3.14 build; the human verifies with `pip install --dry-run --only-binary=:all:`.
- `/tmp` is RAM-backed. Never write temporary files there; use `TMPDIR` (set by `env.sh`).
- Use `N_THREADS` from `config.py` (physical cores). Never call `os.cpu_count()` directly for threading decisions.
- System packages are fixed in `scripts/install_system_packages.sh`. Never add an apt package without asking: the system drive has limited free space.
- Read `docs/ENVIRONMENT.md` and `docs/DECISIONS.md` before starting any milestone.
```

---

## 6. Settings for `config.py` (apply when you reach milestone M0)

| Setting | Value |
|---|---|
| Paths | derived from `Path(__file__).resolve().parent`; never `~` or the current directory |
| `N_THREADS` | environment variable `ASSISTANT_THREADS` if set; otherwise `max(1, (os.cpu_count() or 2) // 2)`. The human sets the exact physical core count after the preflight |
| `MODEL_TIER` | `"3b"` by default; `"1.5b"` as the low-memory fallback |
| Model files | `models/qwen2.5-3b-instruct-q4_k_m.gguf` and `models/qwen2.5-1.5b-instruct-q4_k_m.gguf` |
| `N_CTX` | 2048 |
| `N_BATCH` | 256 |
| `USE_MMAP` / `USE_MLOCK` | `True` / `False` (never lock the model into RAM) |
| Whisper | model dir `models/whisper-base.en`, `compute_type="int8"`, `WHISPER_THREADS = 4` |
| `CONFIRM_MODE` | `"dialog"` |
| `TOOL_TIMEOUT` | 60 seconds |

---

## 7. Definition of done

- [ ] Storage tasks A1 to A5 are done (`STORAGE_LAYOUT_TASK.md`)
- [ ] `docs/ENVIRONMENT.md`, `docs/DECISIONS.md`, `requirements.in`, `requirements-dev.in`, `scripts/preflight.sh`, `scripts/install_system_packages.sh` exist with the exact contents above
- [ ] Both new scripts pass `bash -n`
- [ ] Codex reported the real project path and a "Needs human action" list
- [ ] Human ran `bash scripts/preflight.sh` with no `[FAIL]` lines
- [ ] Human installed system packages with `install_system_packages.sh` (after the space check passed)
- [ ] Python 3.14 wheel check done and recorded
- [ ] Section 5 rules pasted into `AGENTS.md`
