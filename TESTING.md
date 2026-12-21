# Testing Lilt

Use this guide with a configured beta build. The current test environment is Debian, GNOME 48, Wayland and PipeWire.

## A two-minute check

1. Copy the word `bluebird` to your clipboard. Open a blank draft in a text editor and select **Local · Base English** in Lilt.
2. Focus the draft. Tap **Right Alt**, say “The train leaves at nine,” then tap **Right Alt** again. Check that the waveform moves, the sentence appears once and the indicator closes.
3. Dictate “Meet me by the clock.” Check the space between sentences. Repeat a third time to catch input failures after the first recording.
4. Paste on a new line. You should see `bluebird` if clipboard mode is off.
5. Start another recording and switch windows before finishing. Check whether text lands in the wrong window. If it does, stop testing in sensitive apps and report the focus change.
6. Turn on **Copy to clipboard** in Preferences. Dictate a short phrase. The new phrase should be available to paste manually.

## If something goes wrong

| Symptom | What to check |
| --- | --- |
| The waveform stays flat | In Preferences → Microphone, choose an input and press Test. Speak for four seconds. This audio is not saved or transcribed. Check mute and input volume in GNOME Sound. |
| A microphone is disconnected | Reconnect it or reopen Preferences and choose another input. Lilt never switches microphones mid-recording. |
| The transcript stays in Lilt | Copy it from the transcript view. Note the target app and whether you changed focus. |
| Right Alt does nothing | Try **Start dictation** in Lilt. Check the extension, keyboard layout and other dictation shortcuts. |
| The wrong model appears | Check whether offline fallback ran. A missing key or a failed Groq request can trigger it. |

## Before wider testing

- [ ] Verify a clean install, including the Right Alt binding and model setup.
- [ ] Test a fresh sign-in and three consecutive recordings in both a GTK editor and a browser.
- [ ] Check spacing, focus changes, clipboard preservation and recovery after a missing input engine.
- [ ] Confirm uninstall restores the previous shortcut and input settings.

Use synthetic examples for reports. Omit private transcripts, recordings, API keys and identifying screenshots.
