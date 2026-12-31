<p align="center"><img src="https://maginazar.github.io/MagiNazar/ephemera/quill.svg" width="128" alt="Silver quill dissolving into blue flame"></p>

# Ephemera

![Windows Python 3.10+](https://img.shields.io/badge/Windows-Python%203.10%2B-176B68) [![Latest release including prereleases](https://img.shields.io/github/v/release/MagiNazar/ephemera?include_prereleases&sort=date&color=385A85)](https://github.com/MagiNazar/ephemera/releases)

Ephemera is a local-first Windows workspace for temporary AI-assisted development. Start with a local model, give three specialists a coding task, or ask Codex to coordinate the work. In hybrid mode, you write a separate online brief and review each local report before deciding what to share.

[Stable Windows release · v0.2.0](https://github.com/MagiNazar/ephemera/releases/tag/v0.2.0) · [Preview source · v0.5.0 preview 1](https://github.com/MagiNazar/ephemera/archive/refs/heads/main.zip) · [Engineering highlights](#engineering-highlights) · [Changelog](CHANGELOG.md)

The instructions below describe the preview on `main`. The stable release supports Codex sessions. Local teams and experimental hybrid delegation are available in the preview.

Ephemera is independently developed. It is not affiliated with, sponsored by or endorsed by OpenAI.

## Run on Windows

1. Install Python 3.10 or newer with Tkinter. For local mode, install a current version of [Ollama for Windows](https://ollama.com/download/windows) and at least one local chat model. For online mode, install the desktop app that provides Codex and sign in.
2. Download and extract the whole project. Keep the launcher, session module and assets folder together.
3. From the extracted directory, run the following in PowerShell.

```powershell
python -I .\Ephemera.pyw
```

No pip packages are required. **Shortcut** creates a desktop shortcut pointing at this folder. If Ephemera.lnk exists, the app asks before updating it. Windows uses the static transparent icon. Animation stays inside the app.

## Welcome screen

The quill forms when you open Ephemera or start a new session. You can type and send immediately. Clear **Animate quill** on the welcome screen for a still image. The choice lasts until you close the app. At launch, Ephemera follows the Windows animation preference.

The animation runs locally using Tk and `assets/welcome.png`. If the sheet is unavailable, the welcome screen uses the Windows icon.

## Local Ollama · 0.5.0 preview

1. Launch Ephemera. It starts in **Ollama / Local only** every time. Check the badge above the project picker. No Codex account is needed here.
2. Choose an installed chat model. The initial context request is 8,192 tokens. Lower it if memory is tight. Larger windows need more memory. The first response can take a few minutes while the model loads. The same model can stay warm for three minutes between turns.
3. Choose a project. **Project map** scans file and directory names locally and opens an editable preview. Remove any identifying names before inserting it in the draft. Nothing is sent until you press Send. Counts are approximate. The scan skips hidden files, links and several generated folders, limits its work to 30,000 entries or roughly three seconds, and lists at most 100 sample paths.
4. **Attach** individual files for analysis. Chat history and previous attachments are sent back to the selected local model on follow-ups in the same session. Switching local models keeps that context. Images require a vision model. A folder selection alone gives the model no file contents or tools.
5. For changes, select **Review edits** before the first message. Attach the project text files to edit on each turn. Review the diff under **Activity**. Only the exact attached files in the project can be changed, and stale proposals are rejected. Reattach files after applying edits. Local mode has no autonomous editing or command execution.
6. Use **New session** to clear the chat and restart the private service. **Switch to Codex** asks to clear the conversation, project, draft and attachments before starting the online client. Switching back to Ollama also starts clean.

### Local boundaries and troubleshooting

Ephemera runs its own Ollama service on a random IPv4 loopback port, using the installed model directory and a temporary service profile. It requests OLLAMA_NO_CLOUD=1 and refuses to send messages unless Ollama reports cloud features disabled. It never downloads models, uses a remote Ollama address or falls back to Codex. It leaves your ordinary Ollama settings alone. The default Windows installation directories and OLLAMA_MODELS are supported.

The loopback API is accessible to other software on this PC. Use trusted models and a trusted PC. This client cannot guarantee secure erasure, prevent operating-system logs or control unrelated applications. Exported handoffs, clipboard copies, Windows picker history and approved edits can persist. Context usage is an estimate based on the last reply. Long inputs can be truncated by a model. Start fresh with a short handoff when needed.

If no models appear, ensure a local chat model is installed through Ollama, then click **Refresh models** before starting a session. For a startup verification failure, update Ollama. Local mode requires the service to report that cloud features are disabled. If a structured review fails, try a smaller file or another instruction-following model.

## Team · 0.5.0 preview

Open **Team** in the Ollama window after model discovery. Set a model and instructions for each role. The local task starts with your unsent draft and uses the currently attached snapshots. Prior chat is excluded. Assignments last until reset. Teams give advice and code suggestions only. Inspect the activity tabs before appending a report to your local draft.

| Mode | Behavior |
| --- | --- |
| Analyst, Developer or Reviewer | Run one specialist locally. |
| Pipeline | Run all three locally in order. Each receives up to 4,000 characters from each earlier report. |
| Hybrid | An online Codex lead requests local roles and questions using structured replies. |
| Hybrid MCP | Experimental alternative using a local stdio MCP tool and an authenticated loopback connection. |

**Review before sharing.** Both hybrid options start with a blank online brief. Confirm that brief separately. The lead receives coordination instructions and the brief. It can request up to six consultations. Each response pauses in a separate editor. Withhold, press Escape or close the editor to decline. The lead sees a generic unavailable response after a refusal. Only the edited text is returned when you click **Send displayed text to Codex**. Reports may quote private material. Read them carefully. Previous transmissions cannot be recalled.

Hybrid runs use a temporary working folder with read-only permissions. The bridge excludes the local task, original attachments, agent instructions and history from the lead prompt. This controls bridge messages. A working folder is not a read boundary. Account settings, configured tools, services and retention policies still apply. Choose local Pipeline for work that must stay offline. Both online modes are experimental. There is no automatic fallback.

The private Ollama service runs one request at a time with one model loaded. This reduces memory contention. It does not dynamically estimate VRAM. Team outputs are capped at 1,200 generated tokens per role.

### Optional model trials

Run python -I -B benchmark.py in the extracted directory to test local configurations, or pass exact installed model names as arguments. Only synthetic prompts are used. The script prints JSON lines and never executes generated code. It requests a 4,096-token context, temperature zero and a fixed seed. Compare answers as well as timing. These short trials cover dependency identification, defensive C# arithmetic, Unity code review and independent verification.

See [the changelog](CHANGELOG.md) for earlier previews.

## Shared project workflow

**Attach** or **Ctrl+O** opens a multi-file picker. You can also drop Explorer files onto the main window. Click the attachment count to review paths or remove files. Enter a message to send the selected contents to the active provider. The app reads a snapshot when attached. Reattach files after changing them. Each message can include up to eight files with 256 KiB of UTF-8 text and 8 MiB of PNG, JPEG or WebP images combined. PDFs, archives and Office documents are unsupported.

**Handoff** opens an editable local draft with the original request, recent response excerpts and reported file activity. Check for sensitive information and add any decisions or remaining tasks. Copy it, save Markdown, or use it in a new session. The last option resets permissions and leaves the draft unsent. Choose the project again and reattach any files needed. Clipboard contents and exported files can outlive the session.

**Read-only** is the default. Choose a trusted folder and select a mode before the first message.

- **Review edits** keeps the server read-only and requests structured text replacements. Responses appear when complete. Open **Activity**, select a pending file, inspect the diff and apply or reject it. Only Ephemera applies approved files locally. This supports creating and updating UTF-8 text files up to 4 MiB in existing directories. Ambiguous replacements, links, changed files, file deletion and moves are unsupported. Each approval is independent. Avoid simultaneous edits. Ask Codex to reread files after applying changes.
- **Allow edits** gives the server workspace write access for the session. Activity is informational in this mode. It cannot prevent edits or roll them back.

**Activity** shows server-reported commands, tool calls, file changes and turn diffs. Command output and changes made through shell commands may be incomplete. The context estimate uses the last reported token count divided by the model window. The cumulative token counter and account limits are separate.

Closing the main window prompts before discarding a session, draft or attachments. There is no crash recovery or automatic transcript export.

## Online Codex sessions

- Leave the project blank for a disposable working directory, or choose a trusted folder. Read-only is the default. Select **Allow edits** only if persistent file changes are acceptable.
- **Open picker at home** starts the folder dialog in your Windows user folder. Uncheck it to let Windows choose the starting location. The preference lasts until you close Ephemera and defaults to on at launch. Opening the dialog does not select a workspace or erase Windows folder history.
- Leave the model on **Automatic** to use the server default. Pick a specific model to see its supported reasoning levels. Options can vary by account and installed version.
- Press **Enter** to send or **Shift+Enter** for a newline. Responses stream as plain text, then display headings, bold text, inline code and fenced blocks with basic syntax highlighting. **Copy code** puts that block on the system clipboard.
- **Stop** or **Esc** requests interruption of the active turn. **New session** or **Ctrl+N** clears the conversation and draft, resets workspace permissions and retains model preferences. Use **Chat text** to adjust the conversation font from 9 to 18 pt. The input and welcome text keep their original size.
- Token counts and remaining usage windows appear when reported by the server. These are separate metrics. An empty indicator means data is unavailable.

## Codex privacy and permissions

When you select Codex, Ephemera starts the installed app server over standard input and output. In that mode it queries available models and account limits. Before sending a prompt it checks that the server confirms an ephemeral thread with no saved path, the selected sandbox type and the expected approval policy. It requests disabled local memory generation, memory use and prompt history.

**Codex sessions still use online services.** This client does not provide anonymity, guarantee zero retention, disable connected tools, clear service logs or change account data settings. A selected folder is a working directory, not a strict read boundary. Read-only tools may send information to the model. Keep secrets out of prompts and untrusted folders out of the workspace.

**Windows edit mode.** Ephemera asks the edit-session server to prefer [Microsoft Execution Containers](https://learn.chatgpt.com/docs/windows/windows-sandbox) when supported. It does not change your saved configuration. The server must confirm the selected folder and workspace write access. If it returns read-only, check Windows sandbox setup in Codex and start a new session. A permission grant alone does not guarantee that Windows can launch a command.

**Edits can persist.** In edit mode commands can modify files without further approval prompts. Stop, reset and close cannot undo those changes. Use a disposable copy or a version-controlled folder.

## Optional Windows cursors

[Download the Ephemera cursor pack](https://github.com/MagiNazar/ephemera/raw/refs/heads/main/extras/Ephemera-Cursors.zip) (139 KiB)

Take the burning quill with you across Windows. The pack includes animated and still pointers in 32, 48 and 64 px. The flame rises above the silver nib in a four-second loop. Click with the lower-left tip. Start with 32 px for the standard Windows pointer size. Try 48 or 64 px for greater visibility. You can use them without installing Ephemera.

Extract the ZIP somewhere you’ll keep it. Press **Win + R**, enter `main.cpl`, then choose **Pointers → Normal Select → Browse**. Try `Ephemera-32.ani` for a flickering flame or `Ephemera-32.cur` for a still quill. The included guide explains how to restore the standard arrow.

## Engineering highlights

- **Local inference.** The [Ollama runtime](local_engine.py) starts a separate service on the loopback interface and waits for confirmation that cloud features are disabled. If that check fails, the request stops. There’s no automatic switch to Codex.
- **Multi-agent orchestration.** The [team coordinator](team.py) can run one specialist or pass reports from Analyst to Developer to Reviewer. Each role gets its own model and instructions. Sequential execution and a one-model limit reduce GPU memory contention at the cost of reload time when switching models.
- **Human review in hybrid workflows.** An online Codex lead can request local work through structured replies or an experimental [MCP adapter](agent_bridge.py). Both paths pause at the same [review window](team_ui.py). The user can edit the report, send it as displayed, or withhold it. Closing the window withholds the report.
- **Session and edit safeguards.** The [Codex client](session.py) checks temporary status, saved path and permissions before sending a prompt. In [Review edits](project.py), the app checks the current file against the reviewed snapshot before applying an approved change.
- **Responsive desktop UI.** The [Tkinter client](Ephemera.pyw) runs inference requests on worker threads. A queue delivers streamed text and activity updates to the UI thread so the user can interrupt a turn.
- **Evaluation and testing.** The [benchmark](benchmark.py) uses fixed synthetic prompts and records load time, token counts and generation speed. All 61 [offline tests](tests/) passed on Windows for this preview, including checks for redaction, cancellation and stale edits. Live signed-in hybrid delegation still needs verification.

## Engineering findings

**Six configurations produced the same C# overflow bug.** A benchmark task asked for a health update that handles every 32-bit integer input. All six configurations that completed the task subtracted damage from health using 32-bit arithmetic before clamping the result.

For example, with zero health, a maximum of 100 and damage of `int.MinValue`, healing should leave the player at 100. The intermediate result is 2,147,483,648, one above `int.MaxValue`. Checked arithmetic throws. Unchecked arithmetic wraps to a negative value, which the clamp turns into zero. Widening an operand to `long` **before** subtraction avoids that overflow.

The six configurations shared three sets of model weights. I reviewed the generated methods without executing them. This small trial gave me a concrete reason to pair agent review with deterministic boundary tests, especially when several agents agree.

## Verification

Run the offline tests on Windows with a desktop session available for Tk.

```powershell
python -I -m unittest discover -s tests -v
```

The automatic tests simulate server replies. For a live local check, attach a disposable text file, request a one-line change in Review edits and compare the file before and after approval. For a live check, use an empty folder, give the model a random phrase and ask for it in a follow-up. Start a new session and ask again without revealing the phrase. This tests recall only. Test editing separately in a disposable directory.

## Compatibility

Version 0.5.0 preview uses the [Codex App Server protocol](https://developers.openai.com/codex/app-server/). Changes to package layout, account permissions or protocol support can affect discovery and controls. If startup fails, verify desktop sign-in and installation. The optional `CODEX_ELECTRON_RESOURCES_PATH` environment variable must point to a trusted resources directory containing `codex.exe`.

This release is intended for local, individual use. No OpenAI executables or credentials are bundled.

## Acknowledgements

What I appreciate about ChatGPT’s Temporary Chat is the freedom to ask questions, work through an idea, and move on without the app saving the conversation in my chat history. I built Ephemera because I wanted that same freedom in Codex.

I shaped Ephemera’s features and visual direction, proposed the burning quill, and tested the client on Windows. Those tests caught an edit-mode failure that the first automated tests missed.

I developed Ephemera with help from ChatGPT (Zen) and OpenAI Codex. They helped research the app-server protocol, write the Python client and tests, debug Windows sandbox behavior, and document the project. I used ChatGPT’s image generation to create the quill artwork.

## License

The [Ephemera No-Sale License 1.0](LICENSE) covers the code, documentation, quill artwork, animations and cursor pack to the extent the contributors hold those rights.

- Use Ephemera at home, at work and on paid projects.
- Modify and share it for free. Include the license and copyright notices, identify your changes and keep the no-sale terms.
- You may charge for your own services, such as support or customization, and accept voluntary donations that grant no extra access or features.
- You may not sell or paywall Ephemera, modified versions or the included assets, even as part of a paid bundle or subscription.

## Related projects

[Tishari Launcher](https://github.com/MagiNazar/tishari-launcher) brings a little silver wolf pup to your Android screen. Double-tap Tisha to open ChatGPT.
