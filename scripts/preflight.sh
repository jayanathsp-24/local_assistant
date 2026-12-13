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
