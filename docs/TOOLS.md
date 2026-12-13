# Assistant tools

Each command below is an argument list. Backticks group one argument when it contains spaces. Angle brackets identify a validated value. The timeout applies to the subprocess, in seconds. The development CLI runs tools marked `safe` and refuses tools marked `confirm`.

| Tool | Parameters | Risk | Command or local operation | Timeout |
|---|---|---|---|---|
| open_app | name | safe | Look up the installed executable, then launch `<executable>` from the app table below | 10 |
| close_app | name | confirm | `pkill -x <process>` from the app table | 10 |
| open_url | url | safe | Launch `brave-browser --new-tab <http(s)-url>` | 10 |
| web_search | query | safe | Launch `brave-browser --new-tab https://search.brave.com/search?q=<quote_plus(query)>` | 10 |
| new_brave_window | — | safe | Launch `brave-browser --new-window` | 10 |
| private_brave_window | — | safe | Launch `brave-browser --incognito` | 10 |
| play_pause | action, default `toggle` | safe | `playerctl play-pause` for toggle, `playerctl pause` for pause | 10 |
| next_track | — | safe | `playerctl next` | 10 |
| previous_track | — | safe | `playerctl previous` | 10 |
| current_time | — | safe | Read the local clock in Python | — |
| set_volume | percent | safe | `pactl set-sink-volume @DEFAULT_SINK@ <percent>%`, falling back to `wpctl set-volume @DEFAULT_AUDIO_SINK@ <percent>%` if pactl is missing. Percentage clamped to 0–100 | 10 |
| mute_toggle | — | safe | `pactl set-sink-mute @DEFAULT_SINK@ toggle`, falling back to `wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle` if pactl is missing | 10 |
| set_brightness | percent | safe | `brightnessctl set <percent>%`, clamped to 1–100 | 10 |
| battery_status | — | safe | Read the first `/sys/class/power_supply/BAT*/capacity` in Python | — |
| lock_screen | — | safe | `loginctl lock-session` | 10 |
| take_screenshot | — | safe | `gnome-screenshot` when installed | 20 |
| shutdown | — | confirm | `systemctl poweroff` | 10 |
| reboot | — | confirm | `systemctl reboot` | 10 |
| find_file | name | safe | Walk the visible home tree in Python and return up to ten literal name matches | — |
| open_path | path | safe | Launch `xdg-open <absolute-home-path>` for a directory or non-executable regular file | 10 |
| disk_usage | — | safe | `df -h -x tmpfs -x devtmpfs -x squashfs` | 30 |
| biggest_folders | path, default `~` | safe | `du -x -B1 --max-depth=1 <exclusions> -- <absolute-home-directory>`, then rank up to twelve children by size in bytes | 120 |
| recent_errors | — | safe | `journalctl -p err -b --no-pager -n 40` | 30 |
| previous_boot_errors | — | safe | `journalctl -p err -b -1 --no-pager -n 40` | 30 |
| failed_services | — | safe | `systemctl --failed --no-legend` | 30 |
| kernel_warnings | — | safe | `journalctl -k -p warning -b --no-pager -n 40` | 30 |
| crash_reports | — | safe | `ls -lt /var/crash` | 30 |
| memory_status | — | safe | `free -h` | 30 |
| top_processes | — | safe | `ps -eo pid,comm,%cpu,%mem --sort=-%mem`, then take the header and seven rows | 30 |
| disk_health | device, default `/dev/sda` | confirm | `pkexec smartctl -H <device>` for a whole disk matching `/dev/(sd[a-z]\|nvme[0-9]+n[0-9]+\|vd[a-z])` | 30 |
| apt_cleanup | — | confirm | `pkexec apt-get autoremove -y`, followed on success by `pkexec apt-get clean` | 300, 60 |
| vacuum_logs | — | confirm | `pkexec journalctl --vacuum-size=200M` | 30 |
| clear_user_cache | — | confirm | `du -shx -- .`, followed on success by `find . -xdev -mindepth 1 -delete`. Both use the open directory handle for `~/.cache` as their working directory. | 30, 300 |

**Launch** expands to `systemd-run --user --collect --quiet`, followed by one `--setenv=NAME=value` argument per populated session variable, then the executable and its arguments. Variables are checked in the order `DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`.

**Directory exclusions** expand to one literal `--exclude=PATTERN` argument for each of the following patterns in order: `.*`, `bravesoftware`, `chromium`, `firefox`, `password-store`, `passwords`, `snap`, `user data`, `*.pem`, `*.key`, `*.kdbx`, `*.kdb`, `*.p12`, `*.pfx`.

| App name | Launch executable | Close process |
|---|---|---|
| brave, browser | brave-browser | brave |
| files | nautilus | nautilus |
| calculator | gnome-calculator | gnome-calculato |
| text editor | gedit | gedit |
| terminal | gnome-terminal | Closing disabled |
