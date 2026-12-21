![Lilt — Speak a thought. See it in text. Voice dictation for GNOME.](docs/lilt-banner.png)

# Lilt

**Public beta** · [Install from source](INSTALL.md) · [Website](https://nickkronner.com/lilt) · [Testing guide](TESTING.md) · [Report a bug](https://github.com/NyxAetherlink/lilt/issues/new?template=bug.yml)

Lilt puts spoken words at your cursor on GNOME. You can dictate a reply while keeping a link or a code snippet on your clipboard.

**Tap <kbd>Right Alt</kbd> → speak → tap <kbd>Right Alt</kbd> again.** A small waveform follows your voice at the bottom of the screen. When you finish, Lilt inserts the transcript into the focused text field.

> [!IMPORTANT]
> Testing is limited. Use Lilt with caution. Check the wording and destination before sending or saving. [Install the beta from source](INSTALL.md). A packaged release is still in preparation.

## [Watch a dictation replay](https://nickkronner.com/lilt#demo)

[![Lilt listening in a travel note with the Aurora waveform](docs/dictation-demo.png)](https://nickkronner.com/lilt#demo)

See the two Right Alt taps and the actual transcript from a local Whisper test. The replay runs in your browser without microphone access.

## Choose where speech is processed

| Mode | Models | What happens to your audio |
| --- | --- | --- |
| Local | Tiny, Tiny English, Base English, Base multilingual or Small | Transcription runs on your computer with a local model. |
| Custom | OpenAI-compatible speech-to-text server | Your configured server receives the recording and vocabulary hints. |
| Groq | Whisper Large V3 or Turbo | Lilt sends the recording and any vocabulary hints to Groq with your API key. |

In **Preferences → Local models**, click **Download** beside a model. Start with Base English for English dictation. Tiny saves space but may miss more words. For a different server, follow the [custom provider setup](INSTALL.md#choose-a-transcription-engine).

Select a **Local** model before recording if the audio needs to stay on your device. Offline fallback can retry a failed cloud request locally. The original request may already have reached your provider.

## Make it yours

- **Input** — Tap twice or enable hold-to-talk with the GNOME extension.
- **Feedback** — Choose bars or dots, pick a color, or turn on a live phrase preview.
- **Output** — Type into the focused field by default, or switch to clipboard mode for manual pasting.
- **Vocabulary** — Add names and technical terms that come up often.

## Help test Lilt

The reference setup is **Debian, GNOME 48, Wayland and PipeWire**. If you already have a beta build, start with the [two-minute check](TESTING.md#a-two-minute-check). Reports about focus changes, keyboard layouts and consecutive dictations are especially helpful.

---

Built by [Nick Kronner](https://nickkronner.com/). *Lilt* is the rise and fall of a voice.
