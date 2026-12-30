<p align="center"><img src="https://maginazar.github.io/MagiNazar/ephemera/quill.svg" width="128" alt="Silver quill dissolving into blue flame"></p>

# Ephemera

![Windows Python 3.10+](https://img.shields.io/badge/Windows-Python%203.10%2B-176B68) [![Latest release including prereleases](https://img.shields.io/github/v/release/MagiNazar/ephemera?include_prereleases&sort=date&color=385A85)](https://github.com/MagiNazar/ephemera/releases)

A Windows desktop client for temporary conversations with the OpenAI Codex App Server. Keep follow-up questions in one window, then start a fresh session without adding a conversation to the saved thread list.

Ephemera is independently developed. It is not affiliated with, sponsored by or endorsed by OpenAI.

## Run on Windows

1. Install Python 3.10 or newer with Tkinter. Install and sign in to the desktop app that provides Codex on Windows.
2. Download and extract the whole project. Keep the launcher, session module and assets folder together.
3. From the extracted directory, run the following in PowerShell.

```powershell
python -I .\Ephemera.pyw
```

No pip packages are required. **Shortcut** creates a desktop shortcut pointing at this folder. An older launcher or shortcut stays separate.

## Welcome screen

The quill forms when you open Ephemera or start a new session. You can type and send immediately. Clear **Animate quill** on the welcome screen for a still image. The choice lasts until you close the app. At launch, Ephemera follows the Windows animation preference.

The animation runs locally using Tk and `assets/welcome.png`. If the sheet is unavailable, the welcome screen uses the Windows icon.

## First session

- Leave the project blank for a disposable working directory, or choose a trusted folder. Read-only is the default. Select **Allow edits** only if persistent file changes are acceptable.
- **Open picker at home** starts the folder dialog in your Windows user folder. Uncheck it to let Windows choose the starting location. The preference lasts until you close Ephemera and defaults to on at launch. Opening the dialog does not select a workspace or erase Windows folder history.
- Leave the model on **Automatic** to use the server default. Pick a specific model to see its supported reasoning levels. Options can vary by account and installed version.
- Press **Enter** to send or **Shift+Enter** for a newline. Responses stream as plain text, then display headings, bold text, inline code and fenced blocks with basic syntax highlighting. **Copy code** puts that block on the system clipboard.
- **Stop** or **Esc** requests interruption of the active turn. **New session** or **Ctrl+N** clears the conversation and draft, resets workspace permissions and retains model preferences. Use **Chat text** to adjust the conversation font from 9 to 18 pt. The input and welcome text keep their original size.
- Token counts and remaining usage windows appear when reported by the server. These are separate metrics. An empty indicator means data is unavailable.

## Privacy and permissions

Ephemera starts the user's installed app server locally over standard input and output. On launch it queries available models and account limits. Before sending a prompt it checks that the server confirms an ephemeral thread with no saved path, the selected sandbox type and the expected approval policy. It requests disabled local memory generation, memory use and prompt history.

**Temporary sessions still use online services.** This client does not provide anonymity, guarantee zero retention, disable connected tools, clear service logs or change account data settings. A selected folder is a working directory, not a strict read boundary. Read-only tools may send information to the model. Keep secrets out of prompts and untrusted folders out of the workspace.

**Windows edit mode.** Ephemera asks the edit-session server to prefer [Microsoft Execution Containers](https://learn.chatgpt.com/docs/windows/windows-sandbox) when supported. It does not change your saved configuration. The server must confirm the selected folder and workspace write access. If it returns read-only, check Windows sandbox setup in Codex and start a new session. A permission grant alone does not guarantee that Windows can launch a command.

**Edits can persist.** In edit mode commands can modify files without further approval prompts. Stop, reset and close cannot undo those changes. Use a disposable copy or a version-controlled folder.

## Optional Windows cursors

[Download the Ephemera cursor pack](https://github.com/MagiNazar/ephemera/raw/refs/heads/main/extras/Ephemera-Cursors.zip) (148 KB)

Take the burning quill with you across Windows. The pack includes animated and still pointers in 32, 48 and 64 px. The silver nib is the click point. You can use them without installing Ephemera.

Extract the ZIP somewhere you’ll keep it. Press **Win + R**, enter `main.cpl`, then choose **Pointers → Normal Select → Browse**. Try `Ephemera-32.ani` for a flickering flame or `Ephemera-32.cur` for a still quill. The included guide explains how to restore the standard arrow.

## Engineering highlights

- **Checking permissions before sending a prompt.** [The session code](session.py) checks that the server reports a temporary thread with no saved path and the requested permissions. In edit mode it also checks the working folder. A mismatch stops the request before the prompt leaves the client.
- **Streaming replies in a desktop window.** [The Tkinter client](Ephemera.pyw) runs server work on background threads. A queue carries updates back to the UI thread so the window stays responsive while a reply arrives.
- **Testing the protocol.** [Offline tests](tests/) simulate server replies. The [manual checks](#verification) cover behavior that depends on the installed Codex version and the Windows environment.

## Verification

Run the offline tests on Windows with a desktop session available for Tk.

```powershell
python -I -m unittest discover -s tests -v
```

The tests simulate server replies. For a live check, use an empty folder, give the model a random phrase and ask for it in a follow-up. Start a new session and ask again without revealing the phrase. This tests recall only. Test editing separately in a disposable directory.

## Compatibility

Version 0.2.0 uses the [Codex App Server protocol](https://developers.openai.com/codex/app-server/). Changes to package layout, account permissions or protocol support can affect discovery and controls. If startup fails, verify desktop sign-in and installation. The optional `CODEX_ELECTRON_RESOURCES_PATH` environment variable must point to a trusted resources directory containing `codex.exe`.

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
