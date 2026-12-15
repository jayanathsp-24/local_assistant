# Security reporting

If you find an issue, report it privately to the project maintainer through a contact channel you already trust. If the repository host offers private vulnerability reporting for this project, use that channel. If neither route is available, ask the maintainer for a private contact method before sharing details.

Include the source revision if known, the affected tool and input mode, the expected behaviour, and what you observed. A short, sanitized example using a mocked tool is enough to start. Keep credentials, personal paths, voice recordings, and raw action or system logs out of the report. For a confirmation failure, include the lock state and whether the dialog was accepted, cancelled, or timed out.

## Known limitation of the desktop launcher

The assistant asks the user systemd manager to start approved applications with `systemd-run --user --collect --quiet`. This allows Brave to browse even when host policy blocks the assistant’s own outbound traffic. A URL or search query passed to Brave can therefore leave the machine through the browser.

This launcher is also an escape hatch for code that compromises the assistant process. Such code could contact the user manager directly and launch a network-capable process outside the assistant’s restriction. Python’s app allowlist and confirmation gate govern normal tool dispatch. They cannot confine a dependency that already runs with the desktop user’s authority.

A successful firewall test for the assistant process establishes only that process’s network behaviour under the tested configuration. The [threat model](THREAT_MODEL.md) covers the remaining risks, and the [OS setup template](docs/OS_SETUP.md) provides space to record local verification.
