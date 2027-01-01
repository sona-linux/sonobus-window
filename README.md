# SonoBus window

Play music and talk together over the internet with very little delay, in a
SonoBus window made for screen readers. In Sona's menu it is SonoBus
(`sona-sonobus`).

SonoBus's own window cannot be read by a screen reader on Linux. This
window starts SonoBus without its window (Sona's copy with a control
socket, github.com/sona-linux/sonobus) and drives it through that socket.
It offers what a SonoBus player uses in SonoBus's own window:

- Groups: your saved groups (server, group name, password, your name,
  public or not), joining and leaving, a group's link to send to the others
  (Control+K) and adding a group from such a link (Control+Shift+N), and
  the public groups of a server (Control+G).
- People: for each person their volume, pan, mute, solo, whether you send
  them your sound, the quality you ask them to send you and the quality
  you send them, their jitter buffer (automatic, or fixed in milliseconds)
  and its reset, and a private message. Their level, delay (latency) and
  packet loss are said when you ask (L, or F5 for everyone), not all the
  time. Alt+Enter or F4 shows all of one person's settings together.
- Sending: the send quality (Opus at 16 to 256 kilobits a second for each
  channel, or PCM 16, 24 or 32 bit), mono or stereo, muting your sending,
  your microphone level, hearing yourself and its level.
- Receiving: the volume of everyone, muting everyone, the jitter buffer
  for people who join, resetting everyone's buffer.
- The metronome (on, tempo, level, whether the others hear it), recording
  (FLAC, WAV or OGG, 16 or 24 bit, the mix, the mix without you, only you,
  or each person in a file of their own, and the folder), the sound device
  and its buffer size, and options (the volume new people start at, a fixed
  network port).
- The chat, with private messages.

Every function has a control you can see and click, with a name a screen
reader reads, and a key. F1 in the window lists all the keys; Alt by itself or F10 opens
the menus, where each one is written next to its action. Tab goes through
everything, F6 from part to part, and Alt+1 to Alt+7 straight to a part.

The choices are kept. SonoBus keeps your send quality, levels, buffers,
metronome, recording choices and each person's volume, pan, buffer and the
quality you send them (in `~/.config/sonobus`). This window keeps your
groups, the sound device choice and the quality you asked each person for,
and asks them again the next time (in `~/.config/sona/sonobus.json`, only
readable by you, because group passwords are in it).

Not here, on purpose: SonoBus's effects (equalizer, compressor, reverb),
the input mixer with several input groups, file playback and the
soundboard, the latency match, video links (VDO.Ninja), the patchbay, push
to talk, the language and font options and the update check. The control
socket does not offer them yet; the window has the everyday choices.

## Tests

`tests/window-keys-test.sh` types every key on a hidden display and checks
what it did, in SonoBus itself, on the other side and in what was heard:
the real window and the real SonoBus, with two more SonoBus instances on a
connection server of the test's own, each with a private PipeWire, in a
private world (`tests/private.sh`: no network but loopback, no sound
cards, stand-ins for spd-say and the screen reader). It also reads the
window as a screen reader does, and checks that every control has a name
and says its key. The top of the script says how to run it.

This used to be part of Sona Linux (https://github.com/sona-linux/Sona),
which builds it from this repository. It is free software under the GNU
General Public License, version 3 or later, like Sona (see LICENSE).
