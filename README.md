# Local Assistant for Ubuntu

Local Assistant turns spoken or typed requests into desktop actions on Ubuntu Wayland. You can open Calculator, pause music, adjust the volume, or ask how much disk space is available. Speech recognition and language inference run on the machine, and Piper reads the result aloud.

The default language model is **Qwen2.5-3B-Instruct Q4_K_M**, loaded in-process through llama.cpp. It proposes a tool and arguments as structured JSON. Python checks that choice against a registry of 33 tools before anything runs.

## Try it

| Request | What to expect |
|---|---|
| “Open calculator” | Launches the allowlisted GNOME Calculator application if installed. |
| “Pause the music and set volume to 30” | Pauses playback and requests 30% volume on the default audio output. |
| “How much disk space is free?” | Can call the disk-usage tool and summarize its report. |
| “Close calculator” | Shows a confirmation dialog before closing the application under the default settings. |

## Run locally

Use an Ubuntu graphical session with a private `XDG_RUNTIME_DIR`. The commands below assume the repository is in `~/assistant`, its virtual environment is ready, and local model files are in `models/`. For a fresh checkout, follow the [setup playbook](docs/SETUP_PLAYBOOK.md). The model filenames, voice, wake word, and CPU settings are defined in [config.py](config.py).

**Voice mode**

```bash
cd ~/assistant
.venv/bin/python "$PWD/main.py"
```

Say **“Hey Jarvis”**, wait for **“Yes?”**, then give your request. If you configure desktop shortcuts, `SIGUSR1` starts listening and `SIGUSR2` pauses or resumes the wake listener. Pausing releases its microphone stream. The activation hotkey still works while paused.

**Typed input**

```bash
cd ~/assistant
.venv/bin/python "$PWD/main.py" --text
```

Type one request per line. Replies are spoken in this mode too. Press **Ctrl+C** to exit. The assistant keeps its PID in `$XDG_RUNTIME_DIR/assistant.pid` and removes it on orderly shutdown.

## OS setup

See [docs/OS_SETUP.md](docs/OS_SETUP.md)

## How a request runs

```mermaid
flowchart TD
    Wake["Wake word or hotkey"] --> Mic["Microphone and voice activity detection"]
    Mic --> Whisper["faster-whisper · local transcription"]
    Whisper --> Decide["Explicit command match or local LLM"]
    Typed["Typed request"] --> Decide
    Decide -->|Tool choice| Gate["Validate name, arguments and risk"]
    Decide -->|Chat reply| Voice["Piper and aplay"]
    Gate -->|Safe| Tool["Registered Python tool"]
    Gate -->|Confirmation required| Confirm["Check lock state and ask for approval"]
    Confirm -->|Approved and still unlocked| Tool
    Gate --> Log["Private action log"]
    Tool -->|Short result| Voice
    Tool -->|Long result| Summary["Local summarizer without tools"]
    Summary --> Voice
```

## Tool reference

Safe tools run after validation. The seven tools in the last row also require approval. The [full tool reference](docs/TOOLS.md) lists parameters, exact commands, timeouts, and the app allowlist.

| Purpose | Registered tools |
|---|---|
| Apps and Brave | `open_app`, `open_url`, `web_search`, `new_brave_window`, `private_brave_window` |
| Playback and audio | `play_pause`, `next_track`, `previous_track`, `set_volume`, `mute_toggle` |
| Desktop and status | `current_time`, `set_brightness`, `battery_status`, `lock_screen`, `take_screenshot` |
| Home files | `find_file`, `open_path` |
| Read-only diagnostics | `disk_usage`, `biggest_folders`, `recent_errors`, `previous_boot_errors`, `failed_services`, `kernel_warnings`, `crash_reports`, `memory_status`, `top_processes` |
| Confirmation required | `close_app`, `shutdown`, `reboot`, `disk_health`, `apt_cleanup`, `vacuum_logs`, `clear_user_cache` |

## Privacy and limitations

- **Audio and history.** Microphone samples stay in memory. The conversation retains user text and executed tool names. Tool output and summaries stay out of history. Tool activity and denied confirmations are recorded in the private `logs/actions.log`.
- **Confirmation.** The default Zenity dialog selects **No** and expires after 20 seconds. A locked or unverifiable session blocks confirmation-required actions. If a tool times out after making a change, check its state before retrying.
- **Network boundary.** Local inference works offline. Enforcing a network block for the assistant process requires host configuration. Brave starts through the user systemd manager and can send a URL or search query over its own connection. See the [threat model](THREAT_MODEL.md) and [security reporting guide](SECURITY.md).
- **Desktop and performance.** Wayland support includes launching apps and opening Brave tabs or windows. Switching existing tabs and moving windows are outside the tool set. First-time model loading, CPU inference, and speech synthesis can add latency.

## Development checks

The test suite uses mocked models, devices, and system calls. On Linux, the tests require only pytest and its dependencies. From a development environment with pytest and Ruff installed, run:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

The [GitHub Actions workflow](.github/workflows/ci.yml) runs the tests on Python 3.12 and 3.14, checks lint, and audits the runtime and development dependency lists on every push.
