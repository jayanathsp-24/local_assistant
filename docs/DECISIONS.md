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
