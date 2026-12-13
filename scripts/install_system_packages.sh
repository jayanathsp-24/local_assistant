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
