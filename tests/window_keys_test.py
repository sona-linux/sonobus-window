#!/usr/bin/env python3
"""The window's keyboard test: the real window, on a hidden display, with
the real SonoBus under it, in a group with two more SonoBus instances
(Alice and Carol), each with a PipeWire of its own, on a private
connection server. Every key is typed on the hidden display; what it did is
checked in SonoBus itself, on the other side, and in what was heard.

    tests/private.sh tests/window-keys-test.sh WINDOW SONOBUS AOOSERVER

(window-keys-test.sh says more.) Alice plays a 440 Hz tone; the window is
Bob, and Bob's made-up speakers are recorded. What is checked:
  - the window can be read: every control has a name, the ones in the
    window say their key, and the People list has the role that keeps
    Linda's first-letter search away from its letter keys;
  - the Groups list: Enter joins; Control+K copies the link; Control+G,
    public groups, joins one of them;
  - the People list: volume (Left, Right), mute (M), pan (Shift+Left,
    Shift+Home), solo (S), sending to them (D), the quality asked of
    them (Q) and the quality sent to them (Shift+Q) as it arrives on the
    other side, the buffer (B) and its reset (R), their level, delay and
    packet loss said on request (L), the packet counts (Shift+R), all of
    their settings (F4);
  - sending: quality (Control+Shift+S) and mono (Control+Shift+O) as the
    others receive them, muting it, the microphone level, hearing yourself
    and its level;
  - receiving: muting everyone (silence measured), everyone's volume, the
    buffer for people who join, resetting everyone's buffer, F5;
  - the metronome, recording options (F7) and recording (Control+R);
  - chat (Control+T), Control+I, the parts (Alt+3, F6), F1;
  - quitting, and after starting again the choices are kept, and the
    quality asked of Alice is asked again.
"""

import json
import os
import shutil
import subprocess
import sys
import time
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sbtest import (Sound, SonoBus, background, check, failures, heard,  # noqa: E402
                    proved_private, stop, stop_all, wait_for)

SILENT = -60.0
DISPLAY = ":60"


class Rig:
    def __init__(self, window, binary, top, port):
        self.window, self.binary, self.top, self.port = window, binary, top, port
        self.said_log = os.path.join(top, "said.txt")
        self.win_proc = None

    # ---------- the hidden display ----------
    def xdo(self, *args, timeout=10):
        r = subprocess.run(["xdotool", *args], env=self.xenv, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip()

    def window_id(self, name, timeout=10):
        return wait_for(lambda: (self.xdo("search", "--onlyvisible", "--name", f"^{name}$").split() or [None])[-1],
                        timeout, 0.2)

    def focus(self, name):
        wid = self.window_id(name)
        if wid:
            self.xdo("windowfocus", "--sync", wid)
        return wid

    def key(self, *keys, pause=0.5):
        for k in keys:
            self.xdo("key", "--clearmodifiers", k)
            time.sleep(0.15)
        time.sleep(pause)

    def type(self, text):
        self.xdo("type", "--delay", "40", text)
        time.sleep(0.3)

    # ---------- what the window said ----------
    def said_mark(self):
        try:
            return os.path.getsize(self.said_log)
        except OSError:
            return 0

    def said_since(self, mark):
        try:
            with open(self.said_log) as f:
                f.seek(mark)
                return f.read()
        except OSError:
            return ""

    def said(self, mark, text, timeout=8):
        return wait_for(lambda: text in self.said_since(mark), timeout, 0.2)

    # ---------- reading the window as a screen reader does ----------
    def app(self):
        import pyatspi
        desktop = pyatspi.Registry.getDesktop(0)
        for i in range(desktop.childCount):
            a = desktop.getChildAtIndex(i)
            if a is not None and a.name in ("sona-sonobus", ".sona-sonobus-wrapped", "SonoBus"):
                return a
        for i in range(desktop.childCount):
            a = desktop.getChildAtIndex(i)
            if a is not None and any(a.getChildAtIndex(j) is not None and a.getChildAtIndex(j).name == "SonoBus"
                                     for j in range(a.childCount)):
                return a
        return None

    def walk(self, obj, depth=0):
        if obj is None or depth > 40:
            return
        yield obj
        for i in range(obj.childCount):
            try:
                yield from self.walk(obj.getChildAtIndex(i), depth + 1)
            except Exception:  # noqa: BLE001  (a child that went away)
                continue

    def frame(self, title):
        a = self.app()
        if a is None:
            return None
        for i in range(a.childCount):
            f = a.getChildAtIndex(i)
            if f is not None and f.name == title:
                return f
        return None

    def focused(self):
        import pyatspi
        a = self.app()
        for o in self.walk(a):
            try:
                if o.getState().contains(pyatspi.STATE_FOCUSED):
                    return o
            except Exception:  # noqa: BLE001
                continue
        return None

    def focused_name(self):
        o = self.focused()
        return o.name if o is not None else ""


def controls_check(rig, title, want_keys):
    """Every control in the window has a name; in the window itself, every
    one (but the mouse-only buttons under the lists) says its key."""
    import pyatspi
    roles = {pyatspi.ROLE_PUSH_BUTTON, pyatspi.ROLE_TOGGLE_BUTTON, pyatspi.ROLE_CHECK_BOX,
             pyatspi.ROLE_RADIO_BUTTON, pyatspi.ROLE_SLIDER, pyatspi.ROLE_SPIN_BUTTON,
             pyatspi.ROLE_TEXT, pyatspi.ROLE_ENTRY, pyatspi.ROLE_LIST, pyatspi.ROLE_LIST_BOX,
             pyatspi.ROLE_COMBO_BOX}
    f = wait_for(lambda: rig.frame(title), 10)
    if not check(f is not None, f"the window {title!r} can be read on the accessibility bus"):
        return []
    found, unnamed, keyless = [], [], []
    for o in rig.walk(f):
        try:
            role = o.getRole()
            # (visible, not "showing": what is scrolled out of view is not showing)
            showing = o.getState().contains(pyatspi.STATE_VISIBLE)
        except Exception:  # noqa: BLE001
            continue
        if role not in roles or not showing:
            continue
        name = (o.name or "").strip()
        found.append((o.getRoleName(), name))
        if not name:
            unnamed.append(o.getRoleName())
        focusable = o.getState().contains(pyatspi.STATE_FOCUSABLE)
        if want_keys and focusable and role in (pyatspi.ROLE_PUSH_BUTTON, pyatspi.ROLE_TOGGLE_BUTTON,
                                                pyatspi.ROLE_CHECK_BOX, pyatspi.ROLE_SLIDER,
                                                pyatspi.ROLE_SPIN_BUTTON) \
                and name not in ("Send",) and not (o.description or "").strip():
            keyless.append(name)
    check(found and not unnamed, f"{title}: all {len(found)} controls have a name {unnamed or ''}")
    if want_keys:
        check(not keyless, f"{title}: every control says its key {keyless or ''}")
    return found


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    window, binary, aooserver, top = sys.argv[1:]
    proved_private()
    standins = os.path.join(top, "bin")
    for name in ("spd-say", "xdg-open", "linda", "sona-reader"):
        if shutil.which(name) != os.path.join(standins, name):
            raise SystemExit(f"The stand-in {name} is not the one found ({shutil.which(name)}).")
    print("ok    the stand-ins for spd-say, xdg-open, linda and sona-reader are the ones found")

    port = 23998
    folders = {n: os.path.join(top, n) for n in ("alice", "bob", "carol", "server")}
    for f in folders.values():
        os.makedirs(f, exist_ok=True)
    sounds = {n: Sound(folders[n]) for n in ("alice", "bob", "carol")}
    for n, s in sounds.items():
        check(s.start(), f"{n}'s private sound system has made-up speakers and microphone")
    background([aooserver, "-p", str(port)], sounds["alice"].env,
               open(os.path.join(folders["server"], "aooserver.log"), "w"))
    time.sleep(0.5)
    asb = SonoBus(binary, sounds["alice"], "Alice")
    carol = SonoBus(binary, sounds["carol"], "Carol")
    for s in (asb, carol):
        s.start()
        check(bool(s.open_audio().get("running")), f"{s.name}'s SonoBus plays through its own PipeWire")
        s.call("connect", server=f"127.0.0.1:{port}", group="h17band", password="secret word",
               username=s.name)
        check(bool(s.wait_event("group_joined", 15, lambda e: e.get("ok"))), f"{s.name} joins the group")
    carol.call("set_mic", muted=True)

    # Bob's window: one saved group, on the private server
    bob = sounds["bob"]
    conf = os.path.join(bob.env["HOME"], ".config", "sona")
    os.makedirs(conf, exist_ok=True)
    with open(os.path.join(conf, "sonobus.json"), "w") as f:
        json.dump({"groups": [{"name": "Band", "group": "h17band", "server": f"127.0.0.1:{port}",
                               "password": "secret word", "username": "Bob"}]}, f)

    # the hidden display, and the accessibility bus, both private
    xenv = dict(bob.env, DISPLAY=DISPLAY)
    xenv.pop("NO_AT_BRIDGE", None)
    xlog = open(os.path.join(top, "xvfb.log"), "w")
    background(["Xvfb", DISPLAY, "-screen", "0", "1280x1024x24", "-nolisten", "tcp"], xenv, xlog)
    rig = Rig(window, binary, top, port)
    rig.xenv = xenv
    if not wait_for(lambda: subprocess.run(["xdotool", "getmouselocation"], env=xenv,
                                           capture_output=True).returncode == 0, 10):
        raise SystemExit("The hidden display did not start.")
    launcher = os.environ.get("SB_ATSPI_LAUNCHER")
    if launcher:
        background([launcher, "--launch-immediately"], xenv, xlog)
        time.sleep(1)
    os.environ.update({"DISPLAY": DISPLAY, "XDG_RUNTIME_DIR": bob.env["XDG_RUNTIME_DIR"]})

    wenv = dict(xenv, SONA_SONOBUS_BIN=binary, SONA_SAY_LOG=rig.said_log, GSETTINGS_BACKEND="memory",
                GTK_A11Y="atk")
    wlog = open(os.path.join(top, "window.log"), "w")

    def start_window():
        rig.win_proc = background([os.path.join(window, "bin", "sona-sonobus")], wenv, wlog)
        wid = rig.window_id("SonoBus", 20)
        check(bool(wid), "the window opens on the hidden display")
        rig.focus("SonoBus")
        ctl = SonoBus(binary, bob, "Bob's window")
        ctl.path = os.path.join(bob.run, "sona-sonobus.sock")
        ctl.sock = wait_for(ctl._connect, 20, 0.2)
        check(ctl.sock is not None, "the window's own SonoBus answers on its control socket")
        ctl.wait_event("hello", 5)
        wait_for(lambda: ctl.call("audio").get("running"), 10)
        time.sleep(1)
        return ctl

    ctl = start_window()

    # ---------- can it be read ----------
    found = controls_check(rig, "SonoBus", True)
    names = [n for _r, n in found]
    for want in ("Send quality", "Mono or stereo", "Mute my sending", "Microphone level",
                 "Hear myself", "Hear myself level", "Volume of everyone", "Mute everyone",
                 "Buffer for people who join", "Reset everyone's buffer", "Metronome",
                 "Tempo, beats a minute", "Metronome level", "The others hear my metronome",
                 "Record", "Recording options", "Sound device", "Options", "Message to everyone"):
        check(any(n.startswith(want) for n in names), f"the window has a control named {want!r}")
    if not any(n.startswith("Message to everyone") for n in names):
        print("      found:", found)
    import pyatspi
    people = next((o for o in rig.walk(rig.frame("SonoBus")) if o.name == "People"
                   and o.getRole() in (pyatspi.ROLE_LIST, pyatspi.ROLE_LIST_BOX)), None)
    check(people is not None and people.getRole() == pyatspi.ROLE_LIST,
          "the People list has the plain role list (its letter keys are its own, not Linda's search)")

    # ---------- joining ----------
    rig.focus("SonoBus")
    rig.key("alt+1")
    check(rig.focused_name().startswith("Band, group h17band"),
          f"Alt+1 goes to the saved group ({rig.focused_name()!r})")
    m = rig.said_mark()
    rig.key("Return")
    check(wait_for(lambda: ctl.call("status").get("group") == "h17band", 15),
          "Enter on the saved group joins it")
    check(rig.said(m, "Joined h17band", 10), "and the window says it joined, and who is here")
    wait_for(lambda: all((ctl.peer(n) or {}).get("connected") for n in ("Alice", "Carol")), 20)
    sounds["alice"].play_tone(440, -12)
    time.sleep(3)
    _l, _r, base = heard(bob)
    check(base > -30, f"Bob hears Alice's tone ({base:.1f} dBFS)")

    # ---------- the People list ----------
    rig.key("alt+2")
    peers = ctl.call("peers").get("peers", [])
    order = [p["name"] for p in peers]
    rig.key(*(["Up"] * 4))
    rig.key(*(["Down"] * order.index("Alice")))
    check(rig.focused_name().startswith("Alice"), f"Alt+2 goes to the People list, on Alice ({rig.focused_name()!r})")

    def alice():
        return ctl.peer("Alice") or {}

    rig.key("Left")
    check(wait_for(lambda: abs(alice().get("gain", 0) - 0.9) < 0.01, 5), "Left: Alice at 90 percent")
    _l, _r, b = heard(bob)
    check(base - b > 1.0, f"and Bob hears her quieter ({base - b:.1f} dB)")
    rig.key("Right")
    check(wait_for(lambda: abs(alice().get("gain", 0) - 1.0) < 0.01, 5), "Right: back to 100 percent")
    rig.key("m")
    check(wait_for(lambda: alice().get("muted") is True, 5), "M mutes Alice")
    time.sleep(1.5)
    _l, _r, b = heard(bob)
    check(b < SILENT, f"and Bob hears nothing ({b:.1f} dBFS)")
    rig.key("m")
    check(wait_for(lambda: alice().get("muted") is False, 5) and wait_for(lambda: heard(bob)[2] > -30, 8),
          "M again: Bob hears her again")
    rig.key(*(["shift+Left"] * 10))
    check(wait_for(lambda: abs(alice().get("pan", 0) + 1.0) < 0.01, 5), "Shift+Left ten times: Alice all to the left")
    time.sleep(1)
    left, right, _b = heard(bob)
    check(left - right > 20, f"and Bob hears her on the left only ({left:.1f}, {right:.1f})")
    m = rig.said_mark()
    rig.key("shift+Home")
    check(wait_for(lambda: abs(alice().get("pan", 1)) < 0.01, 5) and rig.said(m, "pan center"),
          "Shift+Home: in the middle, and it is said")
    rig.key("s")
    check(wait_for(lambda: alice().get("soloed") is True, 5), "S: solo on")
    rig.key("s")
    check(wait_for(lambda: alice().get("soloed") is False, 5), "S again: solo off")
    rig.key("d")
    check(wait_for(lambda: alice().get("sending_allowed") is False, 5), "D: Bob no longer sends to Alice")
    rig.key("d")
    check(wait_for(lambda: alice().get("sending_allowed") is True, 5), "D again: he sends to her again")

    # the quality Bob asks Alice for: the last but one is PCM 24 bit
    rig.key("q")
    rig.key("End", "Up", "Return")
    check(wait_for(lambda: alice().get("receive_quality_name") == "PCM 24 bit", 5), "Q: Bob asks Alice for PCM 24 bit")
    check(wait_for(lambda: alice().get("incoming_quality") == "PCM 24 bit", 8),
          f"and receives her in PCM 24 bit ({alice().get('incoming_quality')})")
    with open(os.path.join(conf, "sonobus.json")) as f:
        saved = json.load(f)
    check((saved.get("people", {}).get("Alice") or {}).get("receive_quality") == "PCM 24 bit",
          "the window keeps what he asked of Alice")
    # the quality Bob sends Alice: PCM 16 bit is third from the end
    rig.key("shift+q")
    rig.key("End", "Up", "Up", "Return")
    check(wait_for(lambda: alice().get("send_quality_name") == "PCM 16 bit", 5), "Shift+Q: Bob sends Alice PCM 16 bit")
    check(wait_for(lambda: (asb.peer("Bob") or {}).get("incoming_quality") == "PCM 16 bit", 8),
          "and Alice receives Bob in PCM 16 bit")

    # the buffer: Home, then the eighth is "Fixed, 40 milliseconds"
    rig.key("b")
    rig.key("Home", *(["Down"] * 7), "Return")
    check(wait_for(lambda: alice().get("buffer_mode") == "manual" and abs(alice().get("buffer_ms", 0) - 40) < 2, 5),
          f"B: Alice's buffer fixed at 40 milliseconds ({alice().get('buffer_mode')}, {alice().get('buffer_ms')})")
    m = rig.said_mark()
    rig.key("r")
    check(wait_for(lambda: alice().get("buffer_ms", 99) < 40, 5) and rig.said(m, "reset"),
          f"R resets her buffer ({alice().get('buffer_ms')} ms), and says so")
    m = rig.said_mark()
    rig.key("l")
    check(rig.said(m, "Alice: level") and ("delay" in rig.said_since(m))
          and ("packet" in rig.said_since(m)), f"L says her level, delay and packet loss ({rig.said_since(m).strip()!r})")
    m = rig.said_mark()
    rig.key("shift+r")
    check(rig.said(m, "Packet counts for Alice start again"), "Shift+R starts her packet counts again")
    rig.key("F4")
    check(bool(rig.window_id("Settings for Alice")), "F4 opens all of Alice's settings")
    found = controls_check(rig, "Settings for Alice", False)
    check(len(found) >= 10, f"with all her controls ({len(found)})")
    rig.focus("Settings for Alice")
    rig.key("Escape")
    check(wait_for(lambda: not rig.xdo("search", "--onlyvisible", "--name", "^Settings for Alice$"), 5),
          "Escape closes them")
    rig.focus("SonoBus")

    # ---------- sending ----------
    rig.key("ctrl+shift+s")
    rig.key("End", "Up", "Return")
    check(wait_for(lambda: ctl.call("status").get("send_quality_name") == "PCM 24 bit", 5),
          "Control+Shift+S: Bob's send quality PCM 24 bit")
    check(wait_for(lambda: (carol.peer("Bob") or {}).get("incoming_quality") == "PCM 24 bit", 8),
          "and Carol receives him in PCM 24 bit")
    rig.key("ctrl+shift+o")
    rig.key("Home", "Return")
    check(wait_for(lambda: ctl.call("status").get("send_channels") == "mono", 5), "Control+Shift+O: mono")
    check(wait_for(lambda: (carol.peer("Bob") or {}).get("channels") == 1, 8), "and Carol receives one channel")
    rig.key("ctrl+shift+m")
    check(wait_for(lambda: ctl.call("status").get("mic_muted") is True, 5), "Control+Shift+M mutes his sending")
    rig.key("ctrl+shift+m")
    check(wait_for(lambda: ctl.call("status").get("mic_muted") is False, 5), "and again unmutes it")
    rig.key("ctrl+shift+Up")
    check(wait_for(lambda: abs(ctl.call("status").get("mic_gain", 0) - 1.1) < 0.01, 5),
          "Control+Shift+Up: microphone at 110 percent")
    rig.key("ctrl+shift+Down")
    rig.key("ctrl+shift+h")
    check(wait_for(lambda: ctl.call("status").get("monitor_on") is True, 5), "Control+Shift+H: he hears himself")
    rig.key("alt+shift+Down")
    check(wait_for(lambda: abs(ctl.call("status").get("monitor_level", 0) - 0.9) < 0.01, 5),
          "Alt+Shift+Down: hear myself at 90 percent")
    rig.key("ctrl+shift+h")
    check(wait_for(lambda: ctl.call("status").get("monitor_on") is False, 5), "Control+Shift+H again: off")

    # ---------- receiving ----------
    rig.key("ctrl+shift+e")
    check(wait_for(lambda: ctl.call("status").get("output_muted") is True, 5), "Control+Shift+E mutes everyone")
    time.sleep(1.5)
    _l, _r, b = heard(bob)
    check(b < SILENT, f"and Bob hears nobody ({b:.1f} dBFS)")
    rig.key("ctrl+shift+e")
    check(wait_for(lambda: heard(bob)[2] > -30, 8), "Control+Shift+E again: he hears Alice again")
    rig.key("ctrl+shift+Page_Down")
    check(wait_for(lambda: abs(ctl.call("status").get("output_level", 0) - 0.9) < 0.01, 5),
          "Control+Shift+Page Down: everyone at 90 percent")
    rig.key("ctrl+shift+Page_Up")
    rig.key("ctrl+shift+b")
    rig.key("Home", *(["Down"] * 5), "Return")
    check(wait_for(lambda: ctl.call("status").get("default_buffer_mode") == "manual"
                   and abs(ctl.call("status").get("default_buffer_ms", 0) - 20) < 1, 5),
          "Control+Shift+B: the buffer for people who join fixed at 20 milliseconds")
    check(wait_for(lambda: abs(alice().get("buffer_ms", 0) - 20) < 2, 5), "and for Alice too")
    m = rig.said_mark()
    rig.key("ctrl+shift+r")
    check(rig.said(m, "Buffer reset for"), "Control+Shift+R resets everyone's buffer and says so")
    m = rig.said_mark()
    rig.key("F5")
    check(rig.said(m, "You: microphone") and rig.said(m, "Alice: level") and rig.said(m, "Carol: level"),
          "F5 says his own levels and everyone's")

    # ---------- metronome ----------
    rig.key("ctrl+shift+k")
    check(wait_for(lambda: ctl.call("status").get("metronome_on") is True, 5), "Control+Shift+K: metronome on")
    t0 = ctl.call("status").get("metronome_tempo", 0)
    rig.key("alt+shift+Right")
    check(wait_for(lambda: ctl.call("status").get("metronome_tempo", 0) == t0 + 5, 5), "Alt+Shift+Right: 5 faster")
    l0 = ctl.call("status").get("metronome_level", 0)
    rig.key("alt+shift+Page_Down")
    check(wait_for(lambda: ctl.call("status").get("metronome_level", 9) < l0, 5), "Alt+Shift+Page Down: quieter")
    rig.key("ctrl+shift+t")
    check(wait_for(lambda: ctl.call("status").get("metronome_sent") is True, 5),
          "Control+Shift+T: the others hear his metronome")
    rig.key("ctrl+shift+t", "ctrl+shift+k")
    check(wait_for(lambda: ctl.call("status").get("metronome_on") is False, 5), "and off again")

    # ---------- recording ----------
    rig.key("F7")
    check(bool(rig.window_id("Recording Options")), "F7 opens the recording options")
    controls_check(rig, "Recording Options", False)
    rig.focus("Recording Options")
    rig.key("alt+w", "alt+2", "Return")
    check(wait_for(lambda: ctl.call("status").get("record_format") == "wav"
                   and ctl.call("status").get("record_bits") == 24, 5), "WAV, 24 bit is chosen")
    rig.focus("SonoBus")
    rig.key("ctrl+r")
    check(wait_for(lambda: ctl.call("status").get("recording") is True, 5), "Control+R starts recording")
    time.sleep(2)
    rig.key("ctrl+r")
    check(wait_for(lambda: ctl.call("status").get("recording") is False, 5), "Control+R again stops it")
    music = os.path.join(bob.env["HOME"], "Music", "SonoBus")
    files = []
    for root, _d, fs in os.walk(music):
        files += [os.path.join(root, f) for f in fs if f.endswith(".wav")]
    try:
        with wave.open(files[0]) as w:
            bits, frames = w.getsampwidth() * 8, w.getnframes()
    except (IndexError, OSError, wave.Error, EOFError):
        bits, frames = 0, 0
    check(bits == 24 and frames > 48000, f"a 24 bit WAV file with sound is in Music, SonoBus ({bits}, {frames})")

    # ---------- chat, where am I, the parts, help, the link ----------
    rig.key("ctrl+t")
    asb.events.clear()
    rig.type("hello from Bob")
    rig.key("Return")
    ev = asb.wait_event("chat", 8, lambda e: e.get("message") == "hello from Bob")
    check(ev is not None, "Control+T and Enter: Alice gets Bob's chat message")
    m = rig.said_mark()
    rig.key("ctrl+i")
    check(rig.said(m, "In group h17band as Bob"), "Control+I says where he is")
    rig.key("alt+3")
    check(rig.focused_name().startswith("Send quality"), f"Alt+3 goes to Sending ({rig.focused_name()!r})")
    rig.key("F6")
    check(rig.focused_name().startswith("Volume of everyone"), f"F6 goes on to Receiving ({rig.focused_name()!r})")
    rig.key("shift+F6", "shift+F6")
    check(rig.focused_name().startswith("Alice") or rig.focused_name().startswith("Carol"),
          f"Shift+F6 twice goes back to People ({rig.focused_name()!r})")
    rig.key("F1")
    check(bool(rig.window_id("Keyboard Help")), "F1 opens the keyboard help")
    rig.focus("Keyboard Help")
    rig.key("Escape")
    rig.focus("SonoBus")
    rig.key("alt+1")
    m = rig.said_mark()
    rig.key("ctrl+k")
    check(rig.said(m, "The link to Band is copied") and "password" in rig.said_since(m),
          "Control+K copies the group's link and says the password is in it")

    # ---------- public groups ----------
    carol.call("disconnect")
    carol.call("connect", server=f"127.0.0.1:{port}", group="h17open", username="Carol", public=True)
    check(bool(carol.wait_event("group_joined", 15, lambda e: e.get("ok"))), "Carol starts a public group")
    rig.key("ctrl+g")
    check(bool(rig.window_id("Public Groups")), "Control+G opens the public groups")
    controls_check(rig, "Public Groups", False)
    rig.focus("Public Groups")
    m = rig.said_mark()
    rig.key("Return")    # in the server box: look
    check(rig.said(m, "1 public group", 10), "Enter in the server box: it says there is one public group")
    check(wait_for(lambda: rig.focused_name().startswith("h17open, 1 person"), 5),
          f"and the list has it, with the keyboard ({rig.focused_name()!r})")
    rig.key("alt+g")
    check(rig.focused_name().startswith("h17open"), "Alt+G goes to the list too")
    rig.key("Return")
    check(wait_for(lambda: ctl.call("status").get("group") == "h17open", 15),
          "Enter on the public group joins it")
    if rig.window_id("Public Groups", 1):
        rig.focus("Public Groups")
        rig.key("Escape")
    rig.focus("SonoBus")
    m = rig.said_mark()

    # ---------- quitting, and the choices kept ----------
    rig.key("ctrl+q")
    try:
        rig.win_proc.wait(15)
    except subprocess.TimeoutExpired:
        stop(rig.win_proc)
    check(rig.win_proc.returncode == 0, "Control+Q quits the window")
    check(wait_for(lambda: not os.path.exists(ctl.path), 10), "and its SonoBus has quit too")
    ctl.sock.close()
    carol.call("disconnect")
    carol.call("connect", server=f"127.0.0.1:{port}", group="h17band", password="secret word",
               username="Carol")
    ctl = start_window()
    st = ctl.call("status")
    check(st.get("send_quality_name") == "PCM 24 bit" and st.get("send_channels") == "mono"
          and st.get("record_format") == "wav" and st.get("record_bits") == 24,
          "after starting again: send quality, mono and recording are kept")
    rig.focus("SonoBus")
    rig.key("alt+1", "Return")
    check(wait_for(lambda: ctl.call("status").get("group") == "h17band", 15), "he joins the group again")
    check(wait_for(lambda: (ctl.peer("Alice") or {}).get("receive_quality_name") == "PCM 24 bit", 15),
          "and the window asks Alice for PCM 24 bit again")
    check(wait_for(lambda: (ctl.peer("Alice") or {}).get("incoming_quality") == "PCM 24 bit", 10),
          "which is what arrives")
    rig.focus("SonoBus")
    rig.key("ctrl+q")
    try:
        rig.win_proc.wait(15)
    except subprocess.TimeoutExpired:
        stop(rig.win_proc)
    for s in (asb, carol):
        s.quit()
    calls = open(os.path.join(top, "standins.log")).read() if os.path.exists(
        os.path.join(top, "standins.log")) else ""
    check("linda" not in calls and "sona-reader" not in calls, "the screen reader was never started")
    return 0


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    finally:
        stop_all()
    if failures:
        print(f"{len(failures)} FAILED:")
        for f in failures:
            print("  " + f)
        sys.exit(1)
    if code == 0:
        print("All window key checks passed.")
    sys.exit(code)
