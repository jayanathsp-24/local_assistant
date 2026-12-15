# Threat model

The assets in scope are microphone audio, spoken and typed requests, local files, diagnostic output, and the authority to act on the desktop. The assistant runs as the desktop user. Its safety gate governs actions dispatched through the Python tool registry. Host policy governs the wider permissions of that user, subprocesses, and launched apps.

The six threats below follow section 10.1 of the [build guide](docs/local-ai-assistant-guide.md). Host controls in the table describe intended protections. Machine-specific configuration and verification belong in the [OS setup record](docs/OS_SETUP.md).

| Threat | Example | Defence | Residual risk |
|---|---|---|---|
| Model mistakes | Whisper mishears a name or the LLM selects the wrong tool. | Explicit command matching, schema-constrained choices, registered tools, argument checks, and confirmation for higher-risk actions. | A valid request can target the wrong app or setting. A safe tool runs immediately, and a person can approve a mistaken choice. |
| Accidental network traffic | A library tries to fetch a missing model or check for updates. | Local model paths, offline environment flags, and an in-process LLM. The intended host defence is an outbound firewall block for the assistant’s dedicated group, including loopback. | Coverage depends on the actual launch identity and host rules. A launched browser can send the requested URL or search terms. |
| Prompt injection | A journal entry or filename contains instructions disguised as a diagnostic result. | The summarizer receives the result as data and has no tools. Tool results and summaries stay out of conversation history. Dispatch independently checks the tool and arguments. | A misleading result can still produce a convincing spoken answer and influence the user’s next action. |
| Unwanted voice commands | A visitor or a recording says the wake word and gives a command. | The wake listener can be paused. Confirmation defaults to a GUI dialog with a deadline and checks for an unlocked session before and after approval. | The wake word provides no speaker authentication. Safe actions can run after accidental activation. Optional voice confirmation for eligible tools can accept a replayed affirmative. |
| Supply-chain compromise | A compromised dependency or model loader executes code with the user’s permissions. | Local loading limits runtime fetching. Operator controls include selecting trusted publishers, checking model hashes, pinning versions, and auditing dependencies. | A checksum needs a trusted reference. Code already executing in the process can bypass Python validation, access user-readable files, or invoke the launcher. |
| Local privacy leaks | Someone reads action metadata or overhears a diagnostic summary. | Audio stays in memory or in an anonymous playback pipe. History is bounded. The private action log records tool activity, denials, and outcomes. Log retention is an operator decision. | The same account can read its logs. Spoken replies can be overheard, and applications such as Brave handle their own history and storage. |

## Launcher boundary

Desktop launches go through the user systemd manager so a browser can run with its ordinary connectivity. An assistant-specific network block can therefore coexist with a network-enabled launched app. The tool allowlist limits legitimate launch requests, while process-level compromise can reach the same user manager directly. See the [launcher limitation and reporting instructions](SECURITY.md).
