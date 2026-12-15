# Offline personal assistant for Ubuntu

Speak or type a request to control a Wayland desktop or ask about the machine. For example, “open calculator” opens the allowlisted local app, “pause the music and set volume to 30” performs both actions, and “what’s using my disk space?” can request a disk report.

Speech recognition, tool selection, and speech synthesis use local models. The default language model is Qwen2.5-3B-Instruct Q4_K_M, loaded in-process. Python validates tool names and arguments before running an action. Opening a web page or searching hands the address or query to Brave, which can use its own network access.

## Run

Use the project virtual environment with the local model files named in [config.py](config.py). Start from the project root in a logged-in desktop session with a private `XDG_RUNTIME_DIR`. The absolute script path below also gives the hotkey script the process identity it expects.

**Voice mode**

```bash
.venv/bin/python "$PWD/main.py"
```

Say **“Hey Jarvis”**, wait for **“Yes?”**, then give the command. A configured hotkey can send `SIGUSR1` to start listening. A second shortcut can send `SIGUSR2` to pause or resume wake-word listening. Pausing closes the wake microphone stream and leaves hotkey activation available.

**Typed input**

```bash
.venv/bin/python "$PWD/main.py" --text
```

Type one request per line. Replies still use Piper speech. Press Ctrl+C to exit either mode. The assistant maintains `$XDG_RUNTIME_DIR/assistant.pid` while running and removes it on orderly exit.

## OS setup

See [docs/OS_SETUP.md](docs/OS_SETUP.md)

## Architecture

```mermaid
flowchart TD
    Wake["Wake word or activation hotkey"] --> Mic["16 kHz microphone capture and silence detection"]
    Mic --> STT["Local faster-whisper"]
    STT --> Decide["Explicit command matching or local LLM with JSON schema"]
    Typed["Typed request"] --> Decide
    Decide -->|Tool choice| Gate["Registry, argument validation and risk check"]
    Decide -->|Chat reply| Speak["Piper to aplay"]
    Gate -->|safe| Tool["Registered Python tool"]
    Gate -->|confirm| Confirm["Check lock, ask for approval, recheck lock"]
    Confirm -->|Approved and unlocked| Tool
    Gate --> Audit["Private action log"]
    Confirm --> Audit
    Tool -->|Short result| Speak
    Tool -->|Long result| Summary["Local summarizer with no tools"]
    Summary --> Speak
    Tool -->|Launch request| Launcher["User systemd manager starts desktop app"]
```

## Tools

The seven tools in the last row require confirmation. With the default settings, the dialog shows the proposed action and arguments, defaults to **No**, and expires after 20 seconds. A locked or unverifiable session blocks those actions. Exact commands, arguments, and timeouts are in the [tool reference](docs/TOOLS.md).

| Purpose | Registered tools |
|---|---|
| Apps and Brave | `open_app`, `open_url`, `web_search`, `new_brave_window`, `private_brave_window` |
| Playback and audio | `play_pause`, `next_track`, `previous_track`, `set_volume`, `mute_toggle` |
| Desktop and status | `current_time`, `set_brightness`, `battery_status`, `lock_screen`, `take_screenshot` |
| Home files | `find_file`, `open_path` |
| Read-only diagnostics | `disk_usage`, `biggest_folders`, `recent_errors`, `previous_boot_errors`, `failed_services`, `kernel_warnings`, `crash_reports`, `memory_status`, `top_processes` |
| Confirmation required | `close_app`, `shutdown`, `reboot`, `disk_health`, `apt_cleanup`, `vacuum_logs`, `clear_user_cache` |

## Known limitations

- CPU transcription, first-time model loading, tool selection, and spoken replies can each add latency. A valid tool choice can still misunderstand the request.
- Wayland support covers launching apps and opening new Brave tabs or windows. Switching or closing existing tabs and manipulating windows are outside the tool set. Desktop tools also depend on the corresponding application, device, or utility being available.
- File search covers visible, permitted paths under home. Diagnostics report evidence for a person to interpret. A timeout can occur after an action has already taken effect.
- The run commands above launch Python directly. Enforced network isolation depends on how the process is launched and the host rules applied to it. Apps launched by the user systemd manager can have network access. The [threat model](THREAT_MODEL.md) and [security policy](SECURITY.md) describe this boundary.
