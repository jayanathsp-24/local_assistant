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
| Physical CPU cores | 6 |
| Project drive filesystem type | ext4 (home partition); confirm with the preflight |
| Project drive mounted noexec? | No |
| Free space on `/` after cleanup | About 10 GB |
| Python 3.14 wheel check result (`pip install --dry-run --only-binary=:all: ...`) | Passed |
| Model tier chosen (3B or 1.5B) | 1.5B |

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
