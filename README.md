# Temporary Codex

A small Windows launcher for one-off Codex conversations. Ask follow-up questions in the same window, then close it to end the thread. Start in an empty workspace or select a project folder.

## Run

Use Windows with Python 3.10 or newer, Tkinter, and a signed-in Codex desktop installation. No pip packages are required. From the repository root, run

~~~powershell
python -I .\TemporaryCodex.pyw
~~~

1. Leave **Allow edits** unchecked for a first run. Choose a trusted folder only if you want to work with its contents.
2. Type in the bottom box. Press **Enter** to send or **Shift+Enter** to insert a line break.
3. Check **Session verified** for the model and access mode. To switch folders or permissions, close the window and reopen it.

The optional **Create desktop shortcut** button points to the current script location. Keep the folder in place after creating the shortcut.

## What stays temporary?

The launcher starts the bundled Codex app server over standard input and output. It requests an ephemeral thread, disables local Codex memory use and generation, and requests no prompt history. Before sending a prompt it checks the ephemeral flag, absence of a thread path, sandbox type and approval policy. Follow-ups reuse that thread ID.

**Treat prompts as online requests.** The launcher does not guarantee zero retention, change account training settings, disable connected services, or clear service and tool logs. Read-only access can still expose file contents to the model. Selecting a folder sets the working directory and does not guarantee that reads are confined there.

**Allow edits** requests workspace write access without further approval prompts. Commands can change files permanently. Closing the window does not roll changes back. Use a disposable copy of a trusted project for testing.

## Verification

~~~powershell
python -I -m unittest discover -s tests -v
~~~

The offline tests simulate app-server replies. They need no credentials and make no model calls.

For a live check, start with a blank folder, give Codex a random phrase, and ask it to repeat the phrase in a follow-up. Close the window, reopen it, and ask again without revealing the phrase. This checks conversational recall only.

The first Windows trial confirmed a live read-only reply and recall within the window. A new session did not recall the phrase. A separate isolated app-server check found no saved thread in the listing. Live editing remains unverified. If Codex returns a different permission mode, the launcher stops before sending the prompt.

## Compatibility

This independent prototype uses the executable bundled with the Windows desktop app. Package layout and protocol changes may affect startup. If discovery fails, check the desktop installation and sign-in. The script also supports CODEX_ELECTRON_RESOURCES_PATH pointing to a trusted resources directory containing codex.exe.

## Next steps

- Render Markdown and improve dark mode.
- Stream replies and add stop and new-session controls.
- Explore model selection, usage reporting and connected-tool restrictions.
