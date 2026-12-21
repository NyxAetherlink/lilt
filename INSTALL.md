# Install the Linux beta from source

The tested configuration is Debian with GNOME 48, Wayland, PipeWire, IBus and a US keyboard. Run the setup as your desktop user. The shortcut reserves Right Alt across the desktop. If you use AltGr for typing or another shortcut, keep that layout and skip desktop integration.

## Dependencies

On Debian, install the desktop bindings and speech sample utilities.

```sh
sudo apt install python3-pip python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-gtk-3.0 gir1.2-adw-1 gir1.2-secret-1 gir1.2-ibus-1.0 python3-requests pipewire-bin espeak-ng ffmpeg
```

From the repository root, copy the application and extension into your user directory. If you already have a development install, back up any local edits first.

```sh
mkdir -p "$HOME/.local/share/lilt"
cp -R app extension "$HOME/.local/share/lilt/"
python3 "$HOME/.local/share/lilt/app/integrate.py"
```

Sign out and back in to load the GNOME extension. If the installer reports a shortcut conflict, check Settings → Keyboard before retrying. The installer maps Right Alt to the Hanja keysym and migrates the older Lilt shortcut. The extension takes over from the desktop shortcut when it loads.

## Choose a transcription engine

**Groq** — Open Lilt → Preferences and enter your own Groq key. Lilt stores it in the desktop keyring. Cloud transcription sends audio and vocabulary hints to Groq.

**Local Whisper** — In Preferences → Local models, click Download. Lilt installs the runtime from PyPI into its own directory on first use and verifies the model from Hugging Face before installing it. Select the downloaded model under Transcription. Base English (148 MB) works with the built-in sample. Tiny and Tiny English are about 78 MB each. Base multilingual is 148 MB and Small is 488 MB.

**Custom provider** — In Preferences → Custom provider, enter the complete OpenAI-compatible transcription URL, model ID and optional dedicated key. Use HTTPS for remote servers. Local servers can use URLs such as `http://127.0.0.1:8000/v1/audio/transcriptions`. The server must accept a multipart WAV upload and return JSON with a text field. Save, then select Custom under Transcription. Only use servers you trust with your audio and vocabulary. Keys are stored per URL in the desktop keyring. Leaving the key blank reuses any saved key for that URL. Use Forget key for this URL to remove it.

## Verify and remove

Run `python3 -B -m unittest discover -s checks` from the repository root and follow the [dictation check](TESTING.md). The tests use temporary settings and simulated network calls.

To remove desktop integration, quit Lilt and run `python3 "$HOME/.local/share/lilt/app/integrate.py" --remove`. This leaves application files, preferences, models and keyring entries in place. Use **Forget** in Preferences first if you want to remove the saved Groq key.
