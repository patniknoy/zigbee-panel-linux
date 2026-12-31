#!/usr/bin/env python3
"""Zigbee Panel - a desktop window to watch and control Zigbee2MQTT devices.

Runs on the Pi with the screen. It reaches Mosquitto on the other Pi through
an SSH tunnel, so Mosquitto, Zigbee2MQTT and Node-RED need no changes.

  python3 zigbee-panel.py             open the window
  python3 zigbee-panel.py --install   add a desktop icon and a menu entry

Needs: python3, python3-tk, openssh-client.
For photos in the news box also: python3-pil.imagetk.
"""
import ast
import base64
import ctypes
import ctypes.util
import email.utils
import hashlib
import html
import io
import json
import math
import os
import queue
import re
import shlex
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timezone
from xml.etree import ElementTree

APP = "Zigbee Panel"
VERSION = 19
BUILT = "Thursday, 31 December 2026"      # shown in the Settings window
CONF_DIR = os.path.expanduser("~/.config/zigbee-panel")
CONF = os.path.join(CONF_DIR, "settings.json")
KEY = os.path.join(CONF_DIR, "id_ed25519")
WINDOW = os.path.join(CONF_DIR, "window.json")   # the setting buttons, night, pump
MOTOR_LOG = os.path.join(CONF_DIR, "motors.json")   # running time of today
HOME = os.path.join(CONF_DIR, "home.json")   # your own names, kept out of the program
DEFAULTS = {"host": "192.168.1.10", "user": "pi", "base": "zigbee2mqtt"}

# Examples. Your own names belong in home.json: see "Change it for your home" in the README.
# Switches that show how long they have been on or off: (device, side).
TIMERS = [("Bathroom", "right")]
# Sockets that feed a motor: (device, amperes). It runs while the current is higher.
MOTORS = [("Pump Socket", 1.0)]
# Cards appear in this order; any other device comes after these.
ORDER = ["Living Room", "Bedroom", "Kitchen", "Bathroom", "Desk Socket", "Pump Socket"]
LABEL = "DTA"             # a word before "build" in the Settings window
COLS = 3                  # cards per row in the normal window
SIZE = (1180, 850)        # "Default" window size
SMALLEST = (800, 420)     # smallest window you can drag to
TITLE_SHIFT = 46          # XFCE has more buttons right than left, which pushes the
                          # title off centre; this many pixels of blank fix it (0 = off)
SNAP_WIDTH = 275          # panel width while "Snap" is on
SIDES = {"left": ("left", "l1", "1"), "right": ("right", "l2", "2")}

BG, CARD, INK, MUTED = "#808080", "#ffffff", "#16231f", "#5c6b66"
LINE, ON, OFF, WARN = "#d3dcd9", "#0b7f57", "#aab6b2", "#b0400c"
CLOCK, KNOB = "#000000", "#ffffff"                  # digits and date; dot of a switch
# Switches and setting buttons: (box, text)
GREEN, DARK = ("#00d035", "#000000"), ("#4a5450", "#ffffff")
WAIT_ON, WAIT_OFF = ("#7fc48f", "#000000"), ("#79837f", "#000000")
# What has no effect or cannot be used now is grey: on black, on the window, on white.
GREY, GREY_TOP, GREY_WHITE = ("#262c2a", "#66726d"), ("#747a77", "#a4aaa7"), ("#d5dad8", "#98a39f")


class Black:
    """Colours of a normal card."""
    card, ink, muted, line = "#000000", "#f2f6f4", "#a3b1ac", "#000000"
    on, warn, button = "#35c98f", "#ff8f61", "Dark.TButton"


class White:
    """Colours of a card whose timed switch is ON."""
    card, ink, muted, line = CARD, INK, MUTED, LINE
    on, warn, button = ON, WARN, "TButton"


class Orange:
    """Colours of a motor's card while the motor runs too long."""
    card, ink, muted, line = "#b8500f", "#ffffff", "#ffffff", "#b8500f"
    on, warn, button = "#ffffff", "#ffffff", "Dark.TButton"


def dim(colour, k=0.68):
    return "#" + "".join("%02x" % round(int(colour[i:i + 2], 16) * k) for i in (1, 3, 5))


def dims(pair):
    return tuple(dim(c) for c in pair)


# Night mode swaps these colours; the windows are drawn again afterwards.
DAY = {"BG": BG, "CLOCK": CLOCK, "KNOB": KNOB, "GREEN": GREEN, "DARK": DARK,
       "WAIT_ON": WAIT_ON, "WAIT_OFF": WAIT_OFF, "GREY": GREY, "GREY_TOP": GREY_TOP,
       "GREY_WHITE": GREY_WHITE, "NIGHT": False}
DARKER = {"BG": "#1e2221", "CLOCK": "#96a09c", "KNOB": dim(KNOB), "GREEN": dims(GREEN),
          "DARK": dims(DARK), "WAIT_ON": dims(WAIT_ON), "WAIT_OFF": dims(WAIT_OFF),
          "GREY": dims(GREY), "GREY_TOP": ("#282d2b", "#5a635f"),
          "GREY_WHITE": ("#4c5552", "#7b8783"), "NIGHT": True}
NIGHT = False
CARDS = ("card", "ink", "muted", "line", "on", "warn", "button")
DAY_CARDS = {c: {k: getattr(c, k) for k in CARDS} for c in (Black, White, Orange)}
NIGHT_CARDS = {
    Black: {k: v if k == "button" else dim(v) for k, v in DAY_CARDS[Black].items()},
    # At night a white card would light up the room: a lighter grey instead.
    White: dict(zip(CARDS, ("#39423f", "#d3d9d6", "#a0aaa6", "#39423f", "#57c795",
                            "#e08a64", "Dark.TButton"))),
    Orange: {k: v if k == "button" else dim(v, 0.75) for k, v in DAY_CARDS[Orange].items()}}


def use_colours(night):
    globals().update(DARKER if night else DAY)
    for look, colours in (NIGHT_CARDS if night else DAY_CARDS).items():
        for k, v in colours.items():
            setattr(look, k, v)


def lit(colour):
    """This colour, or a softer one at night."""
    return dim(colour) if NIGHT else colour


NIGHTS = ("off", "20", "21", "22", "always")        # first hour of the night; ends at 6
PUMP_LIMITS = (0, 15, 30, 60, 120)                  # minutes; 0: no warning


def is_night(choice, hour):
    return choice == "always" or choice != "off" and (hour >= int(choice) or hour < 6)


def save_json(path, data):
    """Write a file in one step: a power cut leaves the old file or the new one."""
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path + ".new", "w") as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".new", path)


def read_home(d):
    """Check the names of home.json. Returns only the settings that are usable."""
    out = {}
    if isinstance(d, dict):
        if isinstance(d.get("label"), str):
            out["LABEL"] = d["label"][:20]
        for key, name, second in (("timers", "TIMERS", str), ("motors", "MOTORS", float)):
            try:
                rows = [(str(a), second(b)) for a, b in d[key]]
            except (KeyError, TypeError, ValueError):
                continue
            if second is float or all(side in SIDES for _, side in rows):
                out[name] = rows
        if isinstance(d.get("order"), list):
            out["ORDER"] = [str(n) for n in d["order"]]
    return out


def load_home():
    try:
        with open(HOME) as f:
            globals().update(read_home(json.load(f)))
    except (OSError, ValueError):
        pass


def keep_home(program):
    """Builds up to 16 had your names in the program itself: save them once."""
    if os.path.exists(HOME):
        return False
    try:
        with open(program) as f:
            text = f.read()
        if "home.json" in text:             # build 17 or newer: only examples inside
            return False
        found = {}
        for part in ast.parse(text).body:
            if isinstance(part, ast.Assign) and isinstance(part.targets[0], ast.Name):
                name = part.targets[0].id
                if name in ("TIMERS", "MOTORS", "ORDER"):
                    found[name.lower()] = ast.literal_eval(part.value)
        m = re.search(r'"(\w+) build %d, %s"', text)
        found["label"] = m.group(1) if m else ""
        save_json(HOME, found)
        return True
    except (OSError, ValueError, SyntaxError):
        return False


def same(name):
    """Names compare equal whatever their capitals, spaces and underscores."""
    return name.lower().replace("_", " ")


# ---------------------------------------------------------------- SSH


def ssh_base():
    return ["ssh", "-o", "StrictHostKeyChecking=accept-new",
            "-o", "ConnectTimeout=8", "-o", "ControlPath=none"]


def first_login(host, user, password):
    """Use the password once to register a key that can only reach Mosquitto."""
    os.makedirs(CONF_DIR, mode=0o700, exist_ok=True)
    if not (os.path.exists(KEY) and os.path.exists(KEY + ".pub")):
        for f in (KEY, KEY + ".pub"):
            if os.path.exists(f):
                os.remove(f)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "",
                        "-C", "zigbee-panel", "-f", KEY], check=True)
    with open(KEY + ".pub") as f:
        pub = f.read().strip()
    blob = pub.split()[1]
    line = ('restrict,port-forwarding,permitopen="127.0.0.1:1883",'
            'command="/bin/false" ' + pub)
    remote = (
        "umask 077; mkdir -p ~/.ssh && f=~/.ssh/authorized_keys && touch $f && "
        "{ grep -qF %s $f || { [ -z \"$(tail -c1 $f)\" ] || echo >> $f; "
        "echo %s >> $f; }; }" % (shlex.quote(blob), shlex.quote(line)))
    fd, ask = tempfile.mkstemp(prefix="zp-ask-", dir=CONF_DIR)
    try:
        with os.fdopen(fd, "w") as f:
            f.write('#!/bin/sh\nprintf "%s\\n" "$ZP_PW"\n')
        os.chmod(ask, 0o700)
        env = dict(os.environ, SSH_ASKPASS=ask, SSH_ASKPASS_REQUIRE="force",
                   ZP_PW=password)
        env.setdefault("DISPLAY", ":0")
        r = subprocess.run(
            ssh_base() + ["-o", "PubkeyAuthentication=no",
                          "-o", "NumberOfPasswordPrompts=1",
                          "-l", user, "--", host, remote],
            env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
            timeout=40, start_new_session=True)
    finally:
        os.remove(ask)
    if r.returncode:
        raise RuntimeError(explain_ssh(r.stderr, host))


def explain_ssh(err, host):
    low = err.lower()
    if "permission denied" in low:
        return "The username or password was not accepted by %s." % host
    if "host key verification failed" in low or "identification has changed" in low:
        return ("%s no longer has the identity this computer remembers. "
                "If you reinstalled that Pi, run:  ssh-keygen -R %s" % (host, host))
    if any(s in low for s in ("timed out", "no route", "refused", "unreachable")):
        return "%s is not answering. Is that Pi switched on?" % host
    last = [l for l in err.strip().splitlines() if l.strip()]
    return last[-1] if last else "Could not log in to %s." % host


# ---------------------------------------------------------------- MQTT


class Broker(threading.Thread):
    """SSH tunnel plus a small MQTT 3.1.1 client. Talks to the UI by queue."""

    def __init__(self, conf, out):
        super().__init__(daemon=True)
        self.conf, self.out = conf, out
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.sock = self.ssh = None
        self.dir = tempfile.mkdtemp(prefix="zigbee-panel-")

    def run(self):
        wait = 2
        while not self.stop.is_set():
            began = time.time()
            try:
                self.session()
            except Exception as e:  # any failure: report it, then retry
                if not self.stop.is_set():
                    self.out.put(("down", str(e)))
            self.hangup()
            wait = 2 if time.time() - began > 60 else min(wait * 2, 30)
            self.stop.wait(wait)

    def session(self):
        path = os.path.join(self.dir, "mqtt")
        if os.path.exists(path):
            os.remove(path)
        errfile = open(os.path.join(self.dir, "err"), "w+")
        with errfile:
            self.ssh = subprocess.Popen(
                ssh_base() + ["-N", "-o", "BatchMode=yes", "-i", KEY,
                              "-o", "IdentitiesOnly=yes",
                              "-o", "ExitOnForwardFailure=yes",
                              "-o", "ServerAliveInterval=10",
                              "-o", "ServerAliveCountMax=3",
                              "-L", path + ":127.0.0.1:1883",
                              "-l", self.conf["user"], "--", self.conf["host"]],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=errfile, start_new_session=True)
            for _ in range(150):
                if os.path.exists(path):
                    break
                if self.ssh.poll() is not None:
                    errfile.seek(0)
                    err = errfile.read()
                    if "permission denied" in err.lower():
                        self.out.put(("login", None))
                        self.stop.set()
                        return
                    raise RuntimeError(explain_ssh(err, self.conf["host"]))
                if self.stop.wait(0.1):
                    return
            else:
                raise RuntimeError("%s is not answering." % self.conf["host"])
            s = socket.socket(socket.AF_UNIX)
            s.settimeout(10)
            s.connect(path)
            self.sock = s
            self.talk(s)

    def talk(self, s):
        cid = ("zpanel-" + os.urandom(6).hex()).encode()
        body = (b"\x00\x04MQTT\x04\x02" + struct.pack("!H", 60)
                + struct.pack("!H", len(cid)) + cid)
        self.send(0x10, body)
        buf, last_rx, last_ping = b"", time.time(), time.time()
        s.settimeout(5)
        while not self.stop.is_set():
            try:
                data = s.recv(65536)
                if not data:
                    raise RuntimeError("Mosquitto closed the connection.")
                buf += data
                last_rx = time.time()
            except socket.timeout:
                pass
            now = time.time()
            if now - last_ping > 25:
                self.send(0xC0, b"")
                last_ping = now
            if now - last_rx > 70:
                raise RuntimeError("Mosquitto stopped answering.")
            while True:
                pkt, buf = self.take(buf)
                if pkt is None:
                    break
                self.packet(*pkt)

    @staticmethod
    def take(buf):
        n = shift = 0
        i = 1
        while True:
            if i >= len(buf):
                return None, buf
            b = buf[i]
            n |= (b & 127) << shift
            shift += 7
            i += 1
            if not b & 128:
                break
        if len(buf) < i + n:
            return None, buf
        return (buf[0], buf[i:i + n]), buf[i + n:]

    def packet(self, head, body):
        kind = head >> 4
        if kind == 2:
            if body[1]:
                raise RuntimeError("Mosquitto refused the connection (code %d)." % body[1])
            base = self.conf["base"]
            self.subscribe([base + "/bridge/devices", base + "/bridge/state",
                            base + "/bridge/logging", base + "/+",
                            base + "/+/availability"])
            self.out.put(("up", None))
        elif kind == 3:
            n = struct.unpack("!H", body[:2])[0]
            topic = body[2:2 + n].decode("utf-8", "replace")
            self.out.put(("msg", (topic, body[2 + n:], bool(head & 1))))

    def subscribe(self, topics):
        body = b"\x00\x01"
        for t in topics:
            t = t.encode()
            body += struct.pack("!H", len(t)) + t + b"\x00"
        self.send(0x82, body)

    def publish(self, topic, payload):
        t = topic.encode()
        self.send(0x30, struct.pack("!H", len(t)) + t + json.dumps(payload).encode())

    def send(self, head, body):
        n, enc = len(body), b""
        while True:
            b, n = n % 128, n // 128
            enc += bytes([b | 128 if n else b])
            if not n:
                break
        with self.lock:
            if not self.sock:
                raise OSError("not connected")
            self.sock.sendall(bytes([head]) + enc + body)

    def hangup(self):
        with self.lock:
            if self.sock:
                try:
                    self.sock.close()
                except OSError:
                    pass
                self.sock = None
        if self.ssh and self.ssh.poll() is None:
            self.ssh.terminate()
            try:
                self.ssh.wait(3)
            except subprocess.TimeoutExpired:
                self.ssh.kill()

    def close(self):
        self.stop.set()
        self.hangup()
        shutil.rmtree(self.dir, ignore_errors=True)


# ---------------------------------------------------------------- devices

GROUPS = {"light", "switch", "fan", "cover", "lock", "climate"}
SKIP = {"linkquality", "battery", "action"}
ALARMS = {"water_leak", "smoke", "gas", "carbon_monoxide", "tamper", "battery_low"}


def flatten(exposes, parent=None):
    """Turn Zigbee2MQTT 'exposes' into a flat list of simple features."""
    out, colour = [], False
    for e in exposes or []:
        t = e.get("type")
        if t in GROUPS:
            out += flatten(e.get("features"), t)
        elif t == "composite" and e.get("name") in ("color_xy", "color_hs"):
            if not colour:
                colour = True
                out.append(dict(e, type="color", parent=parent, access=7,
                                property=e.get("property", "color")))
        elif e.get("property"):
            out.append(dict(e, parent=parent, access=e.get("access", 1)))
    return out


def label_of(f):
    if f.get("name") == "state" and f.get("parent") in ("switch", "light"):
        return str(f.get("endpoint") or f["parent"]).replace("_", " ").capitalize()
    text = f.get("label") or f.get("name") or f["property"]
    text = text.replace("_", " ")
    text = text[:1].upper() + text[1:]
    ep = f.get("endpoint")
    if ep and not text.lower().endswith(str(ep).lower()):
        text += " " + str(ep).replace("_", " ")
    return text


def show(f, v):
    if v is None or v == "":
        return "-"
    if f.get("type") == "binary":
        words = {"contact": ("Closed", "Open"), "occupancy": ("Motion", "Clear"),
                 "presence": ("Present", "Away"), "water_leak": ("LEAK", "Dry"),
                 "smoke": ("SMOKE", "Clear")}.get(f.get("name"), ("Yes", "No"))
        if v == f.get("value_on", True):
            return words[0] if isinstance(v, bool) else str(v).capitalize()
        return words[1] if isinstance(v, bool) else str(v).capitalize()
    if isinstance(v, float):
        v = ("%.2f" % v).rstrip("0").rstrip(".")
    if isinstance(v, (dict, list)):
        v = json.dumps(v)
    text = str(v)
    return text + (" " + f["unit"] if f.get("unit") else "")


class Device:
    def __init__(self, d):
        self.name = d.get("friendly_name") or d.get("ieee_address", "?")
        defn = d.get("definition") or {}
        self.type = d.get("type", "")
        self.model = " ".join(x for x in (defn.get("vendor"), defn.get("model")) if x)
        self.description = defn.get("description") or "Not supported by Zigbee2MQTT"
        self.disabled = bool(d.get("disabled"))
        self.features = flatten(defn.get("exposes"))
        self.state, self.heard, self.online, self.problem = {}, None, None, ""

    @property
    def title(self):
        return self.name.replace("_", " ")

    def useful(self):
        """False for repeaters and the like: nothing to control or read."""
        return any(f["property"] != "linkquality" and
                   (f["access"] & 2 and f.get("category") != "config"
                    or f["access"] & 1 and f.get("category") is None)
                   for f in self.features)

    def timed(self):
        """Properties of this device that show an on/off timer."""
        gangs = [f for f in self.features if f.get("name") == "state" and f["parent"]]
        return {f["property"] for name, side in TIMERS if same(name) == same(self.name)
                for f in gangs if str(f.get("endpoint")).lower() in SIDES[side]}

    def motor(self):
        """Above how many amperes the motor on this socket runs; None: no motor."""
        if any(f["property"] == "current" for f in self.features):
            return next((a for n, a in MOTORS if same(n) == same(self.name)), None)

    def running(self):
        """True or False, or None while that is not known."""
        amps = self.state.get("current")
        if self.online is False or not isinstance(amps, (int, float)):
            return None
        return self.state.get("state") != "OFF" and amps > self.motor()

    def alarms(self):
        s = self.state
        out = [k.replace("_", " ") for k in sorted(ALARMS) if s.get(k) is True]
        b = s.get("battery")
        if isinstance(b, (int, float)) and b <= 15 and "battery low" not in out:
            out.append("battery low")
        return out

    def status(self):
        """(text, needs_attention)"""
        if self.disabled:
            return "Disabled", False
        if self.online is False:
            return "Offline", True
        if self.problem:
            return self.problem, True
        a = self.alarms()
        if a:
            return ", ".join(a).capitalize(), True
        if self.heard:
            return "Heard " + ago(self.heard), False
        if self.online:
            return "Online", False
        return "Last saved status" if self.state else "No report yet", False


def ago(t):
    s = max(0, time.time() - t)
    if s < 60:
        return "just now"
    if s < 3600:
        return "%d min ago" % (s // 60)
    if s < 86400:
        return "%d h ago" % (s // 3600)
    return "%d days ago" % (s // 86400)


def sync_time(t):
    """Date and time of the last good answer of a site, such as "31 Dec 09:15"."""
    if not t:
        return "never"
    d = datetime.fromtimestamp(t)
    month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[d.month - 1]
    return "%d %s %s" % (d.day, month, d.year if abs(time.time() - t) > 300 * 86400
                         else "%02d:%02d" % (d.hour, d.minute))


def clock(s):
    s = max(0, int(s))
    days, s = divmod(s, 86400)
    text = "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60)
    return "%dd %s" % (days, text) if days else text


def parse_seen(v):
    try:
        if isinstance(v, (int, float)):
            return v / 1000
        return datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
    except (ValueError, AttributeError, TypeError):
        return None


# ---------------------------------------------------------------- power menu


def sudo(*cmd):
    """The command as this user and, if that is refused, through sudo."""
    return [list(cmd), ["sudo", "-n"] + list(cmd)]


ACTIONS = {
    "Power off": lambda: sudo("systemctl", "--no-ask-password", "poweroff"),
    "Reboot": lambda: sudo("systemctl", "--no-ask-password", "reboot"),
    "Log out": lambda: [["xfce4-session-logout", "--logout"]],
}


def run_action(name):
    """Try each command in turn. Returns None, or what went wrong."""
    why = ""
    try:
        for cmd in ACTIONS[name]():
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=30,
                               stdin=subprocess.DEVNULL)
            if r.returncode == 0:
                return None
            why = (r.stderr.strip().splitlines() or ["error %d" % r.returncode])[-1]
    except FileNotFoundError as e:
        why = "the program %s is not installed" % e.filename
    except subprocess.TimeoutExpired:
        why = "no answer"
    return "%s did not work: %s" % (name, why)


# Round pictures of the menu, as PNG.
ICONS = {
    "power": (
        "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAMAAACfWMssAAAAn1BMVEXZNjYAAAD+/v7rmZn/AADYNTXmfHzY"
        "NjbZNjbYNjbZNTXZNTXuqKj0ycn66encR0foh4fYJyfyubn21NS/QEDgXFzfVFTjbm7fQEAAAAAAAAAAAAAA"
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "AAAAAAAAAAAAAADlJ2cMAAAAKHRSTlP+AP//AZX/1S1UabT//////wb//wT///8IAAAAAAAAAAAAAAAAAAAA"
        "kM3wLQAAAcBJREFUeNq1ltm2gyAMRSMGAZFaa4f7/196UTtgEpxWm6eWxYbkJIZAcdBAWkRba28gmvG6trgN"
        "RKeBmHa4Cna1AcFM3S2C6CBr5NYZaA0smLc50MGKORFEDaumkYNXDxvMXym45b6RRAJu5KK3c9DBZnMpaMUt"
        "VSUu2w+IojCVUiJp8A3KjpZKlXlnB/AP9oHQPcF6L1hPIBpZlDfIRBqiBB5h+RTlBVb8ZjuCJPcPxUH1YFUA"
        "BZLTTkqFuatBqRPZhBEkyT/HXe0cbONZZ+orUE3796aPqvFXT3UFEmIbA2LpGBZbEiQUhtZZ4HkMtPo8A2OI"
        "DQcbGqSJIEuiDJJUMjC5Mfk62I0cTGJMSo3FyMFE1cSYqsDESfI485/k0XCw5PU1VCHRxrMCGHdd5isXfpbm"
        "JTd+DE260CjefGpe5NPGcH/9uwd60KvIkWkYXYvuVlHHtpp+sy0ofMiTQKmVUjsHsTnewgcLN7EnS81qRMs+"
        "ynvqy1umJS+0x7w922PR7QW75Sdg+b2aXiu/h0sencwzlzH7jYf1+FN+fHjYOK7o6/cGpOMj2ZAVf2wIXBk7"
        "fzLoTgM5H60t/nKY32j/2egORKBH6WwAAAAASUVORK5CYII="
    ),
    "reboot": (
        "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAMAAACfWMssAAAAn1BMVEXgih4AAAD+/fzrtXHvxZD//wDgih7g"
        "ih7017P459LgjSPgih3gih7npVPiiBzgih7ilDL/gADfih7fih3djBzfih3XgCjeiSDbkiTlnEHtvoL77+Df"
        "ih7fiyDqr2UAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "AAAAAAAAAAAAAACWyDGXAAAAKHRSTlP+AP///wHVl////7ZT/ypq/wKPWTJnBi8H////oUD/AAAAAAAAAAAA"
        "CLTI7wAAAfFJREFUeNqtl+mWgyAMhaOAIC6o3TvL+z/mANWOJqlST++vavk0gWxCtlPA3ewvbqgK8CqqwV1U"
        "GtjXGpD0T78JXk8FMCpO11VQ1fBStXoNHgtYUdW+AmvY0IEFlYZNDYqC/TckqOoxmPK+SCoEJnLe2iVYQ7Lq"
        "OXiEN9T+g6p6ByzUEzxsLhYCGxvA8zaX53PyOoInbm1zN6Y0srHhQua5nP3nHmBPI9SKMp8kLQGDl8AdRfOP"
        "BTUYhGMENeORlxFNI2T8ecegDqDC3G9YK+xkdHwIAkF58IK4zi8su9n1w26JggAyh8ByzgnpxYDOg8jFJu7G"
        "wlsG1B5Eh+HdMcCAYpldBLR+zW22wTLKGIHi1YPE0jIl0gko5pZ+ABRiHyjw5gDZHN5Hg8GCgCFuLAG/Zmf7"
        "PI6BBI4g2UKepmnI3b2tlkbhMnBiyF1ojEuaZjcgQa6YbJSrN8a0IolsQgI+88OG5MDGa7Z02JiAMhrX3XOU"
        "nlNN5oqVNY+EKMfSYzqmJPPlUXzNapUg5zqWx+wKTH0c32ooBnCeWgDfq7pb073u6I9utbfpZO3ONvdWYz0s"
        "W/mQyulPDQ9Zn7RBumcGpARrtfrkSBZOpdo3BK6PnYf1Qffs+EHXnTdHa3Wko3Wr0oZ51To9DfPatSr5KyBF"
        "f+rfESMgE5yMAAAAAElFTkSuQmCC"
    ),
    "logout": (
        "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAMAAACfWMssAAAAn1BMVEUvf9YAAAD+/v6Uvep6reUAAP8wgNae"
        "w+ytzO4vf9Uvf9UvgNYvgNYvftYvf9YugNUugNUvgNYufdUvftUAgP8ugNUkbdsogNdAgL/I3fTP4fYAAAAA"
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "AAAAAAAAAAAAAAB2XPS3AAAAKHRSTlP+AP///wH3//+V2CqWVLhqVNAzZwKsBwYE//8AAAAAAAAAAAAAAAAA"
        "zcqm8QAAAYdJREFUeNqt19l2wiAQBuBRMyhLQjYT2/d/0I6apiEMS7D/Zc75DggDjHAqDHAfx97KRgkA0TXS"
        "9pgHx1oScWLaMQknq4BJN0xRiC2EIloMQ60gkkaHYA3xiJqFaCAZiT58NJCR+2MPc8Z7SdzBTEezdWEL2am3"
        "UIt8CPoP4v2AA4UrrOFQ2l84u9+ry5IqJKcFDq47rwnJ4Q1Ht0Ivafj8leBtBcHv6ytVbGEJSg9eUstjnhAh"
        "DituYCSo45DW6uaXR0/QJiEjLUETh+LGSUmwS/xG4GRDUKUgJxVB4OFaeJSzL4NwU3hcGYn/h1Bd19z4qRYv"
        "TvF2yJICMJ+UXFGR60+O1b7Ksw/y/nIk+JW45eg4vi6rrvCyOn492uVendxVW4stONX50yfgdGqOuA43z9wB"
        "J/T2Ya0LH1bvOo/uvds8ZMoGvXYl61U2D6ZByhjTYFFL9t5Atgm8lzWBNN06bzim0Z2Hjj0Pdk621qi99kwy"
        "bTnbzGM/UDP/LC9FzbzG7H8BOfkBj+UPjTTJbGMAAAAASUVORK5CYII="
    ),
    "screen": (
        "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAMAAACfWMssAAAAn1BMVEVda2YAAAD+/v6utbJdamZca2ZcamVc"
        "amVcamZca2acpaKXoJ1yfnpqamqAgIBAgIDg4+JVgFVgamUAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "AAAAAAAAAAAAAAB+v53MAAAAKHRSTlP+AP//ldVULGm0////BwIE/wYwAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "ypi5twAAAUJJREFUeNrVlt2SgyAMhY8aCPhb+/4Pu6x2p4CgMe3NnssM3wAhJAeNUigFZ3bkDYKMJ8dCcLaE"
        "TGTnS3ByBgUZN52DFlXZE5ANTuS5BlpcyJZBwqWoAC4eAvnlABJE8jko5N6nhTAvhwztIOOGOAL9HdC8QYtb"
        "sn/gFEfHviuoH+M10wt0UaxvK+qjRW4H56hCx7aqMb0l0huGDR+loz7SLXkD47fv2rYr5SOL0wbiPvhLNU8N"
        "yAF0GtAFkDQgBdBoQK8FTQChAfG/QHVyElBY5NtzJAUg+1Z7ASQlV//IA/KSe6a3kbSOvcgbKHT4yPJ2jmJz"
        "HOJjDsWenDWrF3eWl3ezyvIqAF2pIUuOun46AvRDRz/m1INVP8r15kFoV2j5nkH6wJKFV/E6E6i3nUFrzeiu"
        "156cj9aahWa+UZl5oX4AreULooNjpDQAAAAASUVORK5CYII="
    ),
}


# A small motor for the card, green or grey.
MOTOR = {
    "on": (
        "iVBORw0KGgoAAAANSUhEUgAAABwAAAAWCAMAAADkSAzAAAAAYFBMVEUAAAAA0TUA/wAAzjQA0jUAvz8AfwAA"
        "zzQA1CwAzDIAzzQA0DUA6zwA/1UA0DUA0DQA/38AzzQA/z8AqgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "AAAAAAAAAAAAAACFPvPFAAAAGHRSTlMA6wHk3AQCpgsH2on/A2KjApEEAwAAAADj/kGnAAAA40lEQVR42n1S"
        "C7LDIAhkV0jUxHz67n/Xhza2NdMpkx0zLiAsiHTjcNzN6GbfGPLUAAQ9eY8tlMMZN+AQlht9GBDNImDHkHFK"
        "iwI9EtAl8cXJsjqhuRJZ3WFdpMjz7QcVkbVa9/RqGaG9r5oyi8y7YxbZHQExPeqFtVeMwDRdIIJUDwo1xBDI"
        "Adi2DfonHtIu/OgoGeu6errfkb/f7NXOb9RqrVZ79VmkdV1R0qvPp0JBtSlX56LhQyHX9tRL2iaunmkYG+tM"
        "kvnncxkZzhhs/hg4uSPnzvjfPm7SYW2D2ha9p/0PJ68G+V7iOMcAAAAASUVORK5CYII="
    ),
    "off": (
        "iVBORw0KGgoAAAANSUhEUgAAABwAAAAWCAMAAADkSAzAAAAAYFBMVEUAAACLmJR/f3+LmJT///+Kl5OKmJOS"
        "mJidrKeqqqqKlpSSoJtVVVVmZmZmmZl/v39///+SoJt/f///AP//f/8AAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "AAAAAAAAAAAAAABpYd/MAAAAGHRSTlMA6APcAaWMD/8DYv8DBQUEAt0CAQIAAAAgb/oAAAAAtElEQVR42oVS"
        "CRLDIAiUw7tt0uP/by1oTNTp2J3gweISUGMaeJhmYMFPhh2BgBzPfBQWDmDZTprixjr2fkZfJRvIeT4544K6"
        "ak4dgxNl5qpIoKGqp8YeqKm6J+jG2ssk8WPTBUIWEsVhmqHOGmFEEztCjQFSSkA3DXtPZKQcQsj09+Qi5/Jv"
        "jzrjVWfs6qwdorOBsuo6tOptwUdv414+gNdwLWxhgGXuXo8dc9rxJe3YYW/eLwWEBJNtHShMAAAAAElFTkSu"
        "QmCC"
    ),
}


# ---------------------------------------------------------------- desktop


class Desktop:
    """Asks the window manager to keep other windows off a strip of the screen."""

    def __init__(self, root):
        self.root, self.x = root, None
        try:
            x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
            P, L, I = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int
            x.XOpenDisplay.restype, x.XOpenDisplay.argtypes = P, [ctypes.c_char_p]
            x.XInternAtom.restype, x.XInternAtom.argtypes = L, [P, ctypes.c_char_p, I]
            x.XDefaultRootWindow.restype, x.XDefaultRootWindow.argtypes = L, [P]
            x.XQueryTree.argtypes = [P, L, P, P, P, P]
            x.XGetWindowProperty.argtypes = [P, L, L, ctypes.c_long, ctypes.c_long,
                                             I, L, P, P, P, P, P]
            x.XChangeProperty.argtypes = [P, L, L, L, I, I, P, I]
            x.XDeleteProperty.argtypes = [P, L, L]
            x.XSendEvent.argtypes = [P, L, I, ctypes.c_long, P]
            x.XFree.argtypes = x.XFlush.argtypes = [P]
            self.d = x.XOpenDisplay(None)
            if self.d:
                self.x, self.top = x, x.XDefaultRootWindow(self.d)
        except (OSError, AttributeError):
            pass

    def atom(self, name):
        return self.x.XInternAtom(self.d, name.encode(), 0)

    def window(self):
        """The window the window manager knows: the parent of Tk's own."""
        r, parent, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_uint()
        kids = ctypes.c_void_p()
        self.x.XQueryTree(self.d, self.root.winfo_id(), ctypes.byref(r),
                          ctypes.byref(parent), ctypes.byref(kids), ctypes.byref(n))
        if kids:
            self.x.XFree(kids)
        return parent.value

    def read(self, win, name):
        kind, n, left = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_ulong()
        fmt, data = ctypes.c_int(), ctypes.c_void_p()
        self.x.XGetWindowProperty(
            self.d, win, self.atom(name), 0, 64, 0, 0, ctypes.byref(kind),
            ctypes.byref(fmt), ctypes.byref(n), ctypes.byref(left), ctypes.byref(data))
        if not data:
            return []
        out = []
        if fmt.value == 32:
            out = list(ctypes.cast(data, ctypes.POINTER(ctypes.c_long))[:n.value])
        self.x.XFree(data)
        return out

    def area(self):
        """(screen width, height, x, y, width, height of the free part)"""
        w, h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if self.x:
            size = self.read(self.top, "_NET_DESKTOP_GEOMETRY")
            work = self.read(self.top, "_NET_WORKAREA")
            if len(size) >= 2:
                w, h = size[:2]
            if len(work) >= 4:
                return (w, h) + tuple(work[:4])
        return w, h, 0, 0, w, h

    def dress(self, name):
        """Remove the maximize button, and give the taskbar the plain name."""
        if not self.x:
            return
        win = self.window()
        # flags: "functions" is set; functions: resize, move, minimize, close
        hints = (ctypes.c_long * 5)(1, 2 | 4 | 8 | 32, 0, 0, 0)
        kind = self.atom("_MOTIF_WM_HINTS")
        self.x.XChangeProperty(self.d, win, kind, kind, 32, 0, hints, 5)
        text = name.encode()
        self.x.XChangeProperty(self.d, win, self.atom("_NET_WM_VISIBLE_NAME"),
                               self.atom("UTF8_STRING"), 8, 0, text, len(text))
        self.x.XFlush(self.d)

    def round_corners(self, widget, w, h, radius):
        """Cut the corners off a widget. Without the Shape extension: square."""
        if not self.x:
            return
        try:
            ext = ctypes.CDLL(ctypes.util.find_library("Xext") or "libXext.so.6")
        except OSError:
            return

        class Rect(ctypes.Structure):
            _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short),
                        ("w", ctypes.c_ushort), ("h", ctypes.c_ushort)]
        rows = (Rect * h)()
        for y in range(h):
            d = max(radius - y - 0.5, y + 0.5 - (h - radius), 0)
            cut = round(radius - (radius * radius - d * d) ** 0.5)
            rows[y] = Rect(cut, y, w - 2 * cut, 1)
        ext.XShapeCombineRectangles.argtypes = [
            ctypes.c_void_p, ctypes.c_ulong] + [ctypes.c_int] * 3 + [
            ctypes.c_void_p] + [ctypes.c_int] * 3
        ext.XShapeCombineRectangles(self.d, widget.winfo_id(), 0, 0, 0, rows, h, 0, 0)
        self.x.XFlush(self.d)

    def maximized(self):
        if not self.x:
            return bool(self.root.attributes("-zoomed"))
        return self.atom("_NET_WM_STATE_MAXIMIZED_VERT") in self.read(
            self.window(), "_NET_WM_STATE")

    def restore(self):
        """XFCE ignores Tk's own "-zoomed", so ask the window manager to undo it."""
        if not self.x:
            self.root.attributes("-zoomed", False)
            return

        class Message(ctypes.Structure):
            _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong),
                        ("sent", ctypes.c_int), ("display", ctypes.c_void_p),
                        ("window", ctypes.c_ulong), ("kind", ctypes.c_ulong),
                        ("format", ctypes.c_int), ("data", ctypes.c_long * 5),
                        ("spare", ctypes.c_long * 24)]   # XEvent is larger
        m = Message(type=33, window=self.window(), format=32,
                    kind=self.atom("_NET_WM_STATE"))
        m.data[:] = [0, self.atom("_NET_WM_STATE_MAXIMIZED_VERT"),
                     self.atom("_NET_WM_STATE_MAXIMIZED_HORZ"), 1, 0]
        self.x.XSendEvent(self.d, self.top, 0, 0x180000, ctypes.byref(m))
        self.x.XFlush(self.d)

    def frame(self):
        """Left, right, top and bottom thickness of the window's border."""
        e = self.read(self.window(), "_NET_FRAME_EXTENTS") if self.x else []
        return e[:4] if len(e) >= 4 else [0, 0, 0, 0]

    def reserve(self, width=0, top=0, bottom=0):
        """Keep `width` pixels at the right edge free. 0 gives them back."""
        if not self.x:
            return
        win = self.window()
        for name, vals in (("_NET_WM_STRUT_PARTIAL",
                            [0, width, 0, 0, 0, 0, top, bottom, 0, 0, 0, 0]),
                           ("_NET_WM_STRUT", [0, width, 0, 0])):
            if width:
                data = (ctypes.c_long * len(vals))(*vals)
                self.x.XChangeProperty(self.d, win, self.atom(name), 6, 32, 0,
                                       data, len(vals))
            else:
                self.x.XDeleteProperty(self.d, win, self.atom(name))
        self.x.XFlush(self.d)


# ---------------------------------------------------------------- news

NEWS = os.path.join(CONF_DIR, "news.json")   # chosen sources and interval
READ = os.path.join(CONF_DIR, "read.json")   # codes of the stories that were read
SYNC = os.path.join(CONF_DIR, "sync.json")   # when each site last sent its stories
READ_DO = ("keep", "hide", "delete")         # "Read stories"
READ_WHEN = ("opened", "shown")              # "Read means"
READ_KEEP = 5000                             # the oldest codes are forgotten
GONE_KEEP = 8000                             # the same for deleted and purged stories
MINUTES = (2, 5, 15, 30, 60)
SECONDS = (5, 10, 20, 30, 60)      # how long the news box shows one story
AGENT = "Mozilla/5.0 (X11; Linux aarch64) ZigbeePanel/%d" % VERSION


GOOGLE = "https://news.google.com/rss/search?hl=id&gl=ID&ceid=ID:id&q="


def google_news(query):
    return GOOGLE + urllib.parse.quote(query)


def site_news(domain):
    return google_news("site:%s when:2d" % domain)


NEWS_GROUPS = ("News", "Photos", "Funny")
LAYOUTS = ("auto", "whole", "fill")
KEEP = 100                             # stories kept of each site


def lemmy(name):
    return "https://lemmy.world/feeds/c/%s.xml?sort=Hot" % name


# name, site, own feed (None: the site has none, so Google News lists its articles), group
PRESETS = [
    ("Antara", "antaranews.com", "https://www.antaranews.com/rss/terkini.xml", "News"),
    ("BBC Indonesia", "bbc.com/indonesia", "https://feeds.bbci.co.uk/indonesia/rss.xml", "News"),
    ("CNBC Indonesia", "cnbcindonesia.com", "https://www.cnbcindonesia.com/news/rss", "News"),
    ("CNN Indonesia", "cnnindonesia.com", "https://www.cnnindonesia.com/nasional/rss", "News"),
    ("Detik", "detik.com", "https://news.detik.com/rss", "News"),
    ("Kompas", "kompas.com", None, "News"),
    ("Republika", "republika.co.id", "https://www.republika.co.id/rss", "News"),
    ("Tempo", "tempo.co", "https://rss.tempo.co/nasional", "News"),
    ("BBC In Pictures", "bbc.com/news/in_pictures",
     "https://feeds.bbci.co.uk/news/in_pictures/rss.xml", "Photos"),
    ("Lemmy Pics", "lemmy.world/c/pics", lemmy("pics"), "Photos"),
    ("My Modern Met", "mymodernmet.com", "https://mymodernmet.com/feed/", "Photos"),
    ("NASA", "nasa.gov", "https://www.nasa.gov/feeds/iotd-feed/", "Photos"),
    ("9GAG", "9gag.com", "https://9gagrss.com/feed/", "Funny"),
    ("Bored Panda", "boredpanda.com", "https://www.boredpanda.com/feed/", "Funny"),
    ("Lemmy Funny", "lemmy.world/c/funny", lemmy("funny"), "Funny"),
    ("Lemmy Memes", "lemmy.world/c/memes", lemmy("memes"), "Funny"),
    ("Pleated Jeans", "pleated-jeans.com", "https://www.pleated-jeans.com/feed/", "Funny"),
    ("theCHIVE", "thechive.com", "https://thechive.com/feed/", "Funny"),
]


def preset(name, site, feed, group, on=False):
    return {"name": name, "site": site, "on": on, "group": group,
            "urls": ([feed] if feed else []) + ([site_news(site)] if group == "News" else [])}


def code(link):
    """A short code for a story, so that no addresses are kept on the disk."""
    return hashlib.sha1(link.encode("utf-8", "replace")).hexdigest()[:16]


def store_dir():
    """A private folder in memory. It is empty again after the Pi restarts."""
    path = "/dev/shm/zigbee-panel-%d" % os.getuid()
    try:
        os.makedirs(path, mode=0o700, exist_ok=True)
        st = os.lstat(path)
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            return None
        return path
    except OSError:
        return None


def fetch(url, limit=3000000):
    """(address after redirects, content). Only web addresses are opened."""
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        raise ValueError("not a web address")
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.geturl(), r.read(limit)


def plain(text):
    text = html.unescape(re.sub(r"<[a-zA-Z/!][^>]*(>|$)", " ", html.unescape(text or "")))
    return " ".join(text.split())


# "Video: ...", "Video Viral: ...", "[Video] ...", "... | Video", but not
# "Police look for the video" or "Video games: ...".
VIDEO_WORDS = re.compile(
    r"^\W*(live\s+)?(video|videos|vidio)(?!\s*games?\b)\s*(\w+\s*)?[:|\u2013\u2014]"
    r"|^\W*(video|vidio)\s+-\s"                       # "Video - ..."
    r"|[\[(]\s*(\w+\s+)?(video|vidio)\s*[\])]"        # "[Video]", "(with video)"
    r"|[|\u2013\u2014-]\s*(video|vidio)\s*$"          # "... | Video"
    r"|^\W*(watch|tonton|saksikan)\s*:", re.I)
VIDEO_LINK = re.compile(
    r"^https?://(?:[^/]*\.)?(?:20\.detik\.com|youtube\.com|youtu\.be|v\.redd\.it|vimeo\.com|"
    r"streamable\.com|dailymotion\.com|tiktok\.com|redgifs\.com|cnnindonesia\.com/tv)(?:/|$)"
    r"|^https?://(?:video|videos|tv)\.|^https?://[^?#]*/videos?/"
    r"|^https?://[^?#]*\.(?:mp4|webm|mov|m4v|gifv|m3u8)(?:[?#]|$)", re.I)


def marked_video(title, link):
    """True if the title or the address says that the story is a video."""
    return bool(VIDEO_WORDS.search(title) or title.lstrip().startswith("VIDEO ")
                or VIDEO_LINK.search(link))


def holds_video(item, inside):
    """True if the feed's own entry is a video: its first media, before any photo."""
    for c in item.iter():
        if c.tag.rsplit("}", 1)[-1] in ("enclosure", "content") and c.get("url"):
            kind = c.get("type") or c.get("medium") or ""
            if kind.startswith("video") or VIDEO_LINK.search(c.get("url")):
                return True
            break
    first = re.search(r"<(img|video|iframe)\b[^>]*", inside, re.I)
    if first and first.group(1).lower() != "img":
        return first.group(1).lower() == "video" or bool(re.search(
            r"youtube|youtu\.be|vimeo|dailymotion|tiktok|streamable", first.group(0), re.I))
    # A Lemmy post names what it shares as a link.
    return inside.lstrip().startswith("submitted by") and any(
        VIDEO_LINK.search(html.unescape(u)) for u in re.findall(r'href="([^"]+)"', inside))


def parse_feed(raw):
    """Headlines of an RSS or Atom feed: dicts with title, link, time, source, site."""
    if b"<!ENTITY" in raw:
        raise ValueError("unsafe feed")
    out = []
    for e in ElementTree.fromstring(raw.strip()).iter():
        if e.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        got = {"title": "", "link": "", "time": None, "source": "", "site": "",
               "photo": "", "text": "", "video": False}
        inside = body = ""
        for c in e:
            tag, text = c.tag.rsplit("}", 1)[-1], (c.text or "").strip()
            if tag == "title" and not got["title"]:
                got["title"] = plain(text)
            elif tag == "link" and (not got["link"] or c.get("rel") == "alternate"):
                got["link"] = text or c.get("href", "")
            elif tag in ("pubDate", "published", "updated", "date") and not got["time"]:
                try:
                    t = email.utils.parsedate_to_datetime(text)
                    got["time"] = (t if t.tzinfo else
                                   t.replace(tzinfo=timezone.utc)).timestamp()
                except (TypeError, ValueError, IndexError):
                    got["time"] = parse_seen(text)
            elif tag in ("enclosure", "content", "thumbnail") and c.get("url"):
                kind = c.get("type") or c.get("medium") or "image"
                if kind.startswith("image") and not got["photo"]:
                    got["photo"] = c.get("url")
            elif tag in ("description", "summary", "encoded", "content"):
                inside += " " + text
                if tag != "encoded" or not body:
                    body = text[:6000]
            elif tag == "source":
                got["source"], got["site"] = plain(text), c.get("url", "")
        if got["source"] and got["title"].endswith(" - " + got["source"]):
            got["title"] = got["title"][:-len(got["source"]) - 3]
        if not got["photo"]:
            m = re.search(r"""<img\b[^>]*?\bsrc=["']([^"']+)""", inside, re.I)
            got["photo"] = html.unescape(m.group(1)) if m else ""
        # Without what feeds add themselves: "submitted by ...", "The post ... appeared".
        body = re.sub(r"^submitted by .*?\d+ comments?( https?://\S+)?", "", plain(body))
        body = re.sub(r"The post .{0,300} appeared first on .*$", "", body).strip()
        if not got["source"] and body != got["title"]:
            got["text"] = body[:1200]
        if "{{" in got["link"]:     # a mail tool's leftover in the address
            got["link"] = got["link"].split("?")[0]
        got["video"] = marked_video(got["title"], got["link"]) or holds_video(e, inside)
        if got["title"] and got["link"].startswith(("http://", "https://")):
            out.append(got)
    return out


def headlines(url):
    return parse_feed(fetch(url)[1])


def own_feed(site):
    """The feed a website announces on its front page, if it works."""
    where, page = fetch("https://" + site, 600000)
    for tag in re.findall(r"<link\b[^>]*>", page.decode("utf-8", "replace"), re.I):
        if re.search(r"application/(rss|atom)\+xml", tag, re.I):
            m = re.search(r"""href=["']?([^"'\s>]+)""", tag, re.I)
            if m:
                url = urllib.parse.urljoin(where, html.unescape(m.group(1)))
                if headlines(url):
                    return url
    return None


def find_source(typed):
    """Turn "kompas", "9gag" or "bbc.com" into a news source."""
    text = typed.strip()
    word = re.sub(r"[^a-z0-9]", "", text.lower())
    if not word:
        raise ValueError("Type the name of a site, for example: kompas")
    if word.startswith("reddit") or "reddit.com" in text.lower():
        raise ValueError("Reddit closed its public feeds in November 2026, "
                         "so it cannot be added.")
    if word.startswith("imgur"):
        raise ValueError("Imgur has no public feed. It needs a registered key.")
    if word == "lemmy":
        raise ValueError("Type a community too, for example: lemmy cats")
    for p in PRESETS:
        if word in (re.sub(r"[^a-z0-9]", "", p[0].lower()),
                    re.sub(r"[^a-z0-9]", "", p[1])):
            return preset(*p, on=True)

    def works(call, *args):
        try:
            return call(*args)
        except Exception:       # whatever is wrong with this site: try the next
            return None
    m = re.match(r"(?:https?://)?lemmy(?:\.world/c/|\s+)(\w+)/?$", text.lower())
    if m:
        if not works(headlines, lemmy(m.group(1))):
            raise ValueError("Lemmy has no community named \"%s\", or it cannot be "
                             "reached." % m.group(1))
        return {"name": "Lemmy " + m.group(1).capitalize(), "on": True,
                "site": "lemmy.world/c/" + m.group(1), "urls": [lemmy(m.group(1))]}
    if "://" in text and works(headlines, text):       # the address of a feed itself
        host = (urllib.parse.urlsplit(text).hostname or text).removeprefix("www.")
        return {"name": host, "site": host, "on": True, "urls": [text]}
    # A web address, or a name that Google News knows as a publisher.
    m = re.match(r"(?:https?://)?(?:www\.)?([\w-]+(?:\.[\w-]+)+)", text.lower())
    sites, found = [m.group(1)] if m else [], []
    if not m:
        found = works(headlines, google_news(text)) or []
        for h in found:
            host = (urllib.parse.urlsplit(h["site"]).hostname or "").removeprefix("www.")
            if word in host.replace("-", "").replace(".", "") and host not in sites:
                sites.append(host)
        if " " not in text:
            sites += [s for s in (word + ".com", word + ".co.id", word + ".id")
                      if s not in sites]
    for site in sites[:5]:
        feed = works(own_feed, site)
        # One or two stray articles do not make a news site.
        if feed or len(works(headlines, site_news(site)) or ()) >= 3:
            name = site if m else text[:1].upper() + text[1:]
            return {"name": name, "site": site, "on": True,
                    "urls": ([feed] if feed else []) + [site_news(site)]}
    if found:       # not a site: follow it as a subject
        return {"name": text[:1].upper() + text[1:], "site": "news about this subject",
                "on": True, "urls": [google_news(text + " when:2d")]}
    raise ValueError("Nothing found for \"%s\". Check the spelling or the internet "
                     "connection." % text)


class News(threading.Thread):
    """Fetches the chosen sources now and then and hands the headlines to the UI."""

    def __init__(self, out):
        super().__init__(daemon=True)
        self.out, self.wake = out, threading.Event()
        self.minutes, self.sources = 15, [preset(*p, on=p[0] == "Kompas") for p in PRESETS]
        self.status, self.cache = {}, {}
        self.synced = {}        # source -> when it last sent its stories
        self.sync_saved = 0     # when these times were last saved
        self.known = {}         # link -> when it was first seen (0: not new)
        self.asked = {}         # source -> when to ask it again
        self.seconds, self.layout, self.body = 10, "auto", True
        self.no_video = False   # "Hide video stories"
        self.read_do, self.read_when = "keep", "opened"
        self.read = {}          # code of a story -> True: opened, False: only shown
        self.gone = {}          # codes of deleted and purged stories
        self.unsaved = 0        # since when these two have changes (0: none)
        self.sweep = False      # stories were removed: clean up the memory
        self.store = store_dir()
        self.tidy = lambda urls: None
        try:
            with open(NEWS) as f:
                d = json.load(f)
            if d.get("minutes") in MINUTES:
                self.minutes = d["minutes"]
            if d.get("seconds") in SECONDS:
                self.seconds = d["seconds"]
            if d.get("layout") in LAYOUTS:
                self.layout = d["layout"]
            self.body = d.get("text") is not False
            self.no_video = d.get("no_video") is True
            if d.get("hide_read") in READ_WHEN:         # saved by build 15
                self.read_do, self.read_when = "hide", d["hide_read"]
            if d.get("read_do") in READ_DO:
                self.read_do = d["read_do"]
            if d.get("read_when") in READ_WHEN:
                self.read_when = d["read_when"]
            on = set(d.get("on", []))
            for s in self.sources:
                s["on"] = s["name"] in on
            self.sources += [
                {"name": str(c["name"]), "site": str(c["site"]), "custom": True,
                 "on": c["name"] in on, "urls": [str(u) for u in c["urls"]]}
                for c in d.get("custom", [])]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
        try:
            with open(READ) as f:
                d = json.load(f)
            old = not isinstance(d.get("read"), dict)       # build 15 had only this list
            self.read = {str(k): v is True for k, v in (d if old else d["read"]).items()}
            if not old:
                self.gone = dict.fromkeys(map(str, d.get("gone", [])), 1)
        except (OSError, ValueError, AttributeError, TypeError):
            pass
        try:
            with open(SYNC) as f:
                self.synced = {str(k): v for k, v in json.load(f).items()
                               if type(v) in (int, float) and 0 < v < 4e9}
        except (OSError, ValueError, AttributeError):
            pass

    def save(self, look=True):
        try:
            save_json(NEWS, {
                "minutes": self.minutes, "seconds": self.seconds,
                "layout": self.layout, "text": self.body, "no_video": self.no_video,
                "read_do": self.read_do, "read_when": self.read_when,
                "on": self.active(),
                "custom": [{k: s[k] for k in ("name", "site", "urls")}
                           for s in self.sources if s.get("custom")]})
        except OSError:
            pass
        if look:
            self.wake.set()

    def mark(self, ident, opened):
        """This story was read. The newest stand last, so the oldest go first."""
        self.read[ident] = self.read.pop(ident, False) or opened
        while len(self.read) > READ_KEEP:
            self.read.pop(next(iter(self.read)))
        self.unsaved = self.unsaved or time.time()

    def unmark(self, ident):
        """Shown again on request; a story that was opened stays read."""
        if self.read.get(ident) is False:
            del self.read[ident]
            self.unsaved = self.unsaved or time.time()

    def was_read(self, ident):
        return ident in self.read and (self.read_when == "shown" or self.read[ident])

    def drop(self, ident):
        """This story is gone for good, also when its site sends it again."""
        self.gone[ident] = 1
        while len(self.gone) > GONE_KEEP:
            self.gone.pop(next(iter(self.gone)))
        self.unsaved = self.unsaved or time.time()
        self.sweep = True

    def purge(self, names):
        for h in self.stored(names):
            self.drop(code(h["link"]))
        self.save_read()
        self.wake.set()

    def stored(self, names=None):
        """The stories in memory of these sites, or of all."""
        return [h for n in (list(self.cache) if names is None else names)
                for h in self.cache.get(n, ()) if code(h["link"]) not in self.gone]

    def save_read(self):
        if self.unsaved:
            self.unsaved = 0
            try:
                save_json(READ, {"read": self.read, "gone": list(self.gone)})
            except OSError:
                pass

    def save_sync(self, wait=0):
        """Once an hour is enough while running: this spares the SD card."""
        if self.synced and time.time() - self.sync_saved >= wait:
            self.sync_saved = time.time()
            try:
                save_json(SYNC, dict(self.synced))
            except OSError:
                pass

    def active(self):
        return [s["name"] for s in self.sources if s["on"]]

    def forget(self, name):
        for kept in (self.cache, self.status, self.asked, self.synced):
            kept.pop(name, None)

    def change_minutes(self, minutes):
        self.minutes = minutes
        self.asked.clear()
        self.save()

    def recall(self):
        """The stories of an earlier run, if the Pi has not been restarted since."""
        try:
            with open(os.path.join(self.store, "stories.json")) as f:
                self.cache = {n: [h for h in rows if h["link"] and h["title"]]
                              for n, rows in json.load(f).items()}
            for h in (h for rows in self.cache.values() for h in rows):
                h.setdefault("video", marked_video(h["title"], h["link"]))  # kept by v13
            self.known = {h["link"]: 0 for rows in self.cache.values() for h in rows}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.cache = {}

    def keep(self):
        if not self.store:
            return
        try:
            save_json(os.path.join(self.store, "stories.json"), self.cache)
        except OSError:
            pass
        self.tidy(h["photo"] for rows in list(self.cache.values()) for h in rows if h["photo"])

    def run(self):
        self.recall()
        if self.cache:
            self.publish()
        while True:
            self.wake.clear()
            self.check()
            again = [self.asked.get(n, 0) for n in self.active()]
            self.wake.wait(max(1, min(again) - time.time()) if again else None)

    def check(self):
        """Ask the sites whose turn it is. The others keep what they have."""
        due = [s for s in list(self.sources)
               if s["on"] and self.asked.get(s["name"], 0) <= time.time()]
        for s in due:
            why = self.ask(s)
            self.status[s["name"]] = why
            if not why:
                self.synced[s["name"]] = int(time.time())
            # Without an answer, for example just after a start, try again soon.
            wait = min(2, self.minutes) if why else self.minutes
            self.asked[s["name"]] = time.time() + wait * 60
        swept, self.sweep = self.sweep, False
        self.publish()
        if due or swept:
            self.keep()
        if due:
            self.save_sync(3600)

    def ask(self, s):
        """Fetch one site. Returns None, or why it did not work."""
        why, name = "no stories", s["name"]
        for url in s["urls"]:
            try:
                got = headlines(url)
            except OSError:
                why = "not reachable"
                continue
            except Exception:       # one odd feed must not stop the others
                why = "unreadable"
                continue
            if s.get("group") != "News" and any(h["photo"] for h in got):
                got = [h for h in got if h["photo"]]
            if got:
                # Some feeds repeat a post, or hold only the last few. Keep the
                # posts seen before, each once and with its first time.
                seen = time.time() if name in self.cache else 0
                old = {h["link"]: h for h in self.cache.get(name, ())}
                got = [h for h in got if code(h["link"]) not in self.gone]
                for h in got:
                    kept = old.setdefault(h["link"], h)
                    kept.setdefault("text", h["text"])
                    kept["video"] = h["video"]
                    self.known.setdefault(h["link"], seen)
                self.cache[name] = sorted(
                    old.values(), key=lambda h: h["time"] or 0, reverse=True)[:KEEP]
                return None
        return why

    def publish(self):
        """Take turns, so that a busy site does not push the others out."""
        rows = {}
        for n, got in list(self.cache.items()):
            left = [h for h in got if code(h["link"]) not in self.gone]
            if len(left) != len(got):
                self.cache[n] = left
        lists = [(n, self.cache.get(n, ())) for n in self.active()]
        recent = time.time() - max(5, self.minutes) * 60
        for rank in range(max((len(got) for _, got in lists), default=0)):
            turn = [dict(got[rank], by=n, new=self.known.get(got[rank]["link"], 0) > recent)
                    for n, got in lists if len(got) > rank]
            for h in sorted(turn, key=lambda h: h["time"] or 0, reverse=True):
                rows.setdefault(h["link"], h)
        links = {h["link"] for got in list(self.cache.values()) for h in got}
        self.known = {k: v for k, v in self.known.items() if k in links}
        self.out.put(("news", list(rows.values())))


def around(data, box):
    """Paused: new stories come around the ones in the box, not between them."""
    here = {h["link"]: h for h in data if h["link"] in box}
    block = [here[link] for link in box if link in here]
    if not block:
        return data
    at = data.index(block[0])
    return ([h for h in data[:at] if h["link"] not in here] + block
            + [h for h in data[at:] if h["link"] not in here])


def larger(url, width):
    """Some sites put the photo's width in its address. Ask for a bigger one."""
    if "ichef.bbci.co.uk" in url:
        return re.sub(r"/(standard|ws|news)/\d+/", r"/\1/%d/" % width, url)
    if "detik.net.id" in url or "akcdn" in url:
        return re.sub(r"([?&]w)=\d+", r"\1=%d" % width, url)
    return url


class Photos(threading.Thread):
    """Loads, shrinks and combines photos. The small versions are kept in memory files."""

    def __init__(self, ready):
        super().__init__(daemon=True)
        self.ready, self.want, self.got = ready, queue.PriorityQueue(), {}
        self.count, self.store, self.made = 0, store_dir(), {}
        try:
            from PIL import Image, ImageFilter, ImageOps, ImageTk
            self.Image, self.ImageTk = Image, ImageTk
            self.ImageOps, self.ImageFilter = ImageOps, ImageFilter
        except ImportError:
            self.Image = None

    def file(self, url):
        return os.path.join(self.store, hashlib.sha1(url.encode()).hexdigest() + ".jpg")

    def get(self, url, now=True):
        """The photo, None while it is loading, or False if there is none."""
        if not self.Image or not url:
            return False
        if url in self.got:
            self.got[url] = self.got.pop(url)       # keep what is used most recently
            return self.got[url]
        self.got[url] = None
        self.count += 1
        self.want.put((0 if now else 1, -self.count, url))
        while len(self.got) > 16:
            self.got.pop(next(iter(self.got)))
        return None

    def retry(self):
        """Give photos that could not be loaded another chance."""
        for url in [u for u, im in list(self.got.items()) if im is False]:
            self.got.pop(url, None)

    def load(self, url, width, box):
        """Fetch a photo of at most `box` pixels. None if that fails."""
        for address in dict.fromkeys((larger(url, width), url)):
            try:
                with self.Image.open(io.BytesIO(fetch(address, 25000000)[1])) as im:
                    if im.width * im.height > 60000000:
                        raise ValueError("too large")
                    im.draft("RGB", box)
                    im = self.ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail(box)
                    return im
            except Exception:       # a broken photo must never stop the news
                continue
        return None

    def run(self):
        while True:
            url = self.want.get()[2]
            im = None
            try:
                if self.store:
                    with self.Image.open(self.file(url)) as f:
                        im = f.convert("RGB")
            except Exception:
                pass
            if im is None:
                im = self.load(url, 800, (560, 800))
                if im and self.store:
                    try:
                        im.save(self.file(url), "JPEG", quality=80)
                    except OSError:         # memory full: show it without keeping it
                        pass
            self.got[url] = im or False
            self.ready(url)

    def tidy(self, urls):
        """Delete the files of photos whose story is gone."""
        if not self.store:
            return
        keep = {os.path.basename(self.file(u)) for u in urls}
        try:
            for name in os.listdir(self.store):
                if name.endswith(".jpg") and name not in keep:
                    os.remove(os.path.join(self.store, name))
        except OSError:
            pass

    def shade(self, w, h, words):
        """How dark each row must be, so that white words stay readable."""
        m = self.Image.new("L", (1, h))
        start = max(0, h - words - 45)
        for y in range(h):
            low = min(1, max(0, (y - start) / 55)) * 205
            high = max(0, 1 - y / 62) * 200
            m.putpixel((0, y), int(max(low, high)))
        return m.resize((w, h))

    @staticmethod
    def crops_well(im, w, h):
        """Auto: fill the box only with a large photo that loses little by it."""
        k = max(w / im.width, h / im.height)
        return k <= 1 and w * h / (im.width * im.height * k * k) >= 0.75

    def compose(self, im, w, h, words, layout, master):
        whole = layout == "whole" or layout == "auto" and not self.crops_well(im, w, h)
        key = (id(im), w, h, words, whole, NIGHT)
        if key in self.made:
            return self.made[key][0]
        fast, good = self.Image.BILINEAR, self.Image.LANCZOS
        if whole:
            tiny = self.ImageOps.fit(im, (max(1, w // 8), max(1, h // 8)), fast)
            out = tiny.filter(self.ImageFilter.GaussianBlur(3)).resize((w, h), fast)
            out = out.point(lambda v: v // 2)
            k = min(w / im.width, h / im.height)        # as large as the box allows
            part = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), good)
            # Between the words if there is room, otherwise partly behind them.
            free = h - 40 - words - part.height
            y = 40 + free // 2 if free >= 0 else round((h - part.height) * 0.4)
            out.paste(part, ((w - part.width) // 2, y))
        else:
            # Cut the edges so that the box is full. Of tall pictures, keep more of the top.
            out = self.ImageOps.fit(im, (w, h), good, centering=(0.5, 0.3))
        out.paste((0, 0, 0), (0, 0, w, h), self.shade(w, h, words))
        if NIGHT:
            out = out.point(lambda v: v * 68 // 100)
        self.made[key] = self.ImageTk.PhotoImage(out, master=master), im
        while len(self.made) > 12:
            self.made.pop(next(iter(self.made)))
        return self.made[key][0]

    def fade(self, im, high, top=False):
        """Darken the top or bottom `high` pixels softly, for words on the photo."""
        high = min(im.height, high)
        m = self.Image.new("L", (1, high))
        for y in range(high):
            m.putpixel((0, high - 1 - y if top else y),
                       int((150 if top else 215) * min(1, y / (high * 0.55))))
        im.paste((0, 0, 0), (0, 0 if top else im.height - high), m.resize((im.width, high)))

    def light(self, w, h, left, master):
        key = ("light", w, h, left, NIGHT)
        if key not in self.made:
            m = self.Image.new("L", (w, 1))
            for x in range(w):
                m.putpixel((x if left else w - 1 - x, 0), int((90 if NIGHT else 165) * (1 - x / w) ** 1.6))
            im = self.Image.new("RGBA", (w, h), (255, 255, 255, 0))
            im.putalpha(m.resize((w, h)))
            self.made[key] = self.ImageTk.PhotoImage(im, master=master), None
        return self.made[key][0]


class Mail(queue.Queue):
    """A queue that wakes the window, so that it need not keep looking."""

    def __init__(self):
        super().__init__()
        self.out, self.bell = os.pipe()
        os.set_blocking(self.out, False)
        os.set_blocking(self.bell, False)

    def put(self, item):
        super().put(item)
        try:
            os.write(self.bell, b"1")
        except OSError:             # full: the window is already being woken
            pass

    def heard(self):
        try:
            os.read(self.out, 65536)
        except OSError:
            pass


# ---------------------------------------------------------------- window


def start_ui():
    load_home()
    try:
        import tkinter as tk
        from tkinter import ttk, colorchooser, font as tkfont
    except ImportError:
        sys.exit("Please run first:  sudo apt install -y python3-tk")

    fonts = {}

    def font_of(spec):
        """Fonts are made once: measuring text is what costs most time here."""
        if spec not in fonts:
            fonts[spec] = tkfont.Font(font=spec)
        return fonts[spec]

    try:
        from PIL import Image, ImageDraw, ImageFont, ImageTk
    except ImportError:             # the panel works without, but with rough edges
        Image = None
    shapes = {}

    def shape(w, h, r, colour):
        """Picture of a box with smooth round corners."""
        key = (w, h, r, colour)
        if key not in shapes:
            if len(shapes) > 400:
                shapes.clear()
            k = 8                   # drawn 8 times larger, then made small: smooth edges
            m = Image.new("L", (w * k, h * k), 0)
            d, a = ImageDraw.Draw(m), 2 * r * k - 1
            for x in (0, (w - 2 * r) * k):
                for y in (0, (h - 2 * r) * k):
                    d.ellipse((x, y, x + a, y + a), fill=255)
            if w > 2 * r:
                d.rectangle((r * k, 0, (w - r) * k - 1, h * k), fill=255)
            if h > 2 * r:
                d.rectangle((0, r * k, w * k, (h - r) * k - 1), fill=255)
            im = Image.new("RGBA", (w, h), colour)
            im.putalpha(m.resize((w, h), Image.BOX))
            shapes[key] = ImageTk.PhotoImage(im)
        return shapes[key]

    def keep(c, im):
        """Tk shows a picture only as long as someone keeps it."""
        c.pics = getattr(c, "pics", [])[-60:] + [im]
        return im

    def player(c, x, y, z, running, grey=False, t=None):
        """What the news does now, z wide, with its middle at x, y: play or pause."""
        c.delete("play")
        fill, ink = GREY if grey else GREEN if running else DARK
        scaled(c, x - z // 2, y - z // 2, z, z, z // 2, fill, min(1, grow(t)), "play")
        parts = [[(21, 15), (48, 30), (21, 45)]] if running else [      # in 60ths of z
            [(a, 17), (a + 8, 17), (a + 8, 43), (a, 43)] for a in (18, 34)]
        if not Image:
            for p in parts:
                c.create_polygon([(x + (a - 30) * z / 60, y + (b - 30) * z / 60)
                                  for a, b in p], fill=ink, tags="play")
            return
        key, k = ("play", z, running, ink), 8
        if key not in shapes:
            m = Image.new("L", (z * k, z * k), 0)
            for p in parts:
                ImageDraw.Draw(m).polygon([(a * z * k / 60, b * z * k / 60) for a, b in p],
                                          fill=255)
            im = Image.new("RGBA", (z, z), ink)
            im.putalpha(m.resize((z, z), Image.BOX))
            shapes[key] = ImageTk.PhotoImage(im)
        c.create_image(x - z // 2, y - z // 2, image=keep(c, shapes[key]), anchor="nw",
                       tags="play")

    def cross(c, x, y, colour, size=10):
        """An X with its middle exactly at x, y."""
        key, k = ("x", size, colour), 8
        if not Image:
            for d in (1, -1):
                c.create_line(x - 4, y - 4 * d, x + 4, y + 4 * d, fill=colour, width=2)
            return
        if key not in shapes:
            n = size * k
            m = Image.new("L", (n, n), 0)
            d = ImageDraw.Draw(m)
            w, z = int(1.4 * k), n - 1          # two bars, the same on every side
            d.polygon([(0, w), (w, 0), (z, z - w), (z - w, z)], fill=255)
            d.polygon([(z, w), (z - w, 0), (0, z - w), (w, z)], fill=255)
            im = Image.new("RGBA", (size, size), colour)
            im.putalpha(m.resize((size, size), Image.BOX))
            shapes[key] = ImageTk.PhotoImage(im)
        c.create_image(x - size // 2, y - size // 2, image=keep(c, shapes[key]), anchor="nw")

    def box(c, x, y, w, h, r, colour, tags=()):
        """A box with round corners of radius r on canvas c, on whole pixels."""
        r = min(r, w // 2, h // 2)
        if Image:
            c.create_image(x, y, anchor="nw", image=keep(c, shape(w, h, r, colour)), tags=tags)
            return
        for cx in (x, x + w - 2 * r):
            for cy in (y, y + h - 2 * r):
                c.create_oval(cx, cy, cx + 2 * r - 1, cy + 2 * r - 1, fill=colour,
                              outline=colour, tags=tags)
        c.create_rectangle(x + r, y, x + w - r, y + h, fill=colour, width=0, tags=tags)
        c.create_rectangle(x, y + r, x + w, y + h - r, fill=colour, width=0, tags=tags)

    def write(c, x, y, text, font, colour, anchor="n", tags=()):
        """Text with the middle of its capitals exactly at height y."""
        up = font_of(font).metrics("ascent")
        base = y + (round(up / 0.93 * 0.73) + 1) // 2
        c.create_text(x, base - up, anchor=anchor, text=text, font=font, fill=colour, tags=tags)

    def even(n):
        return 2 * round(n / 2)

    def bounce(w, step):
        """Call step(t) for half a second; at the end step(None): at rest."""
        w.moving = began = time.time()

        def go():
            if not w.winfo_exists() or w.moving != began:
                return
            t = time.time() - began
            if t >= 0.5 or not w.winfo_viewable():
                w.moving = 0
                step(None)
                return
            step(t)
            w.after(25, go)
        go()

    def spring(t):
        """From 0 to 1, a little too far, and back."""
        return 1 if t is None else 1 - math.exp(-8 * t) * math.cos(14 * t)

    def grow(t):
        """Size of a button that was just chosen."""
        return 1 if t is None else 1 - 0.14 * math.exp(-6 * t) * math.cos(17 * t)

    def scaled(c, x, y, w, h, r, colour, k, tags=()):
        """A box, scaled by k around its middle."""
        a, b = even(w * k), even(h * k)
        box(c, x + (w - a) // 2, y + (h - b) // 2, a, b, round(r * k), colour, tags)

    bold_file = [None]

    def digit_file():
        """The font file for the clock; "" if it is not known."""
        if bold_file[0] is None:
            bold_file[0] = ""
            for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",):
                if Image and os.path.exists(path):
                    bold_file[0] = path
        return bold_file[0]

    class Clock(tk.Canvas):
        """Top of the window: clock, date and setting buttons, on one canvas.

        In Snap there is no room for the buttons: there they appear over the upper
        part of the clock while the mouse is on it, and nothing moves.
        """

        def __init__(self, app, master):
            k, snap = app.k, app.snapped
            self.app, self.snap = app, snap
            # Always the same height, so the cards keep their place.
            self.high = round(118 * k / 0.76) if snap else 138
            super().__init__(master, bg=BG, highlightthickness=0, width=10, height=self.high)
            self.gap = max(2, round(4 * k)) if snap else 8      # window colour above the cards
            self.day = app.f["n" if snap else "h"]
            self.commands = {"Default": app.toggle_default, "Custom": app.toggle_custom,
                             "Always top": app.toggle_top, "Snap": app.toggle_snap}
            self.on, self.grey = dict.fromkeys(self.commands, False), ()
            self.places, self.digits = {}, (0, 0, 0, 0)
            self.since = 0          # when the buttons appeared (0: hidden)
            self.wide, self.pop, self.text, self.numbers = 0, (None, 1), ("", ""), []
            self.bind("<Configure>", self.lay_out)
            self.bind("<Enter>", self.moved)
            self.bind("<Motion>", self.moved)
            self.bind("<Leave>", lambda e: self.after(80, self.gone))
            self.bind("<Button-1>", self.clicked)

        def lay_out(self, e):
            if e.width == self.wide:
                return
            self.wide = w = e.width
            snap, k = self.snap, self.app.k / 0.76
            px = round(95 * k) if snap else 130
            # A little narrower than the font itself; in Snap also closer to the colon.
            self.slim = (0.915 if snap else 0.94) if digit_file() else 1
            while True:             # the largest digits that fit in the width
                big = tkfont.Font(family=self.app.fam, size=-px, weight="bold")
                half = big.measure("00")
                colon = round(px * 0.26) if snap else big.measure(":")
                full = round((2 * half + colon) * self.slim)
                if full <= w + round(px * 0.08) or px <= 20:
                    break
                px -= 1
            self.big, self.px, self.parts = big, px, (half, colon)
            tall = round(px * 0.73)                     # height of the digits themselves
            down = self.high + self.gap                 # where the cards begin
            if snap:                # equal space above the clock and under the date
                top = round((down - tall - 20 * k) / 2)
                day = top + tall + round(13 * k)
            else:                   # the date halfway between the clock and the cards
                top = 14
                day = (top + tall + down) // 2
            x = (w - full) // 2
            self.delete("all")
            self.digits = (x, top, w - x, top + tall)
            write(self, w // 2, day, "", self.day, CLOCK, tags="date")
            names = list(self.commands)
            if snap:                # one row, as wide as the cards
                side = self.gap + 1
                wide, high = (w - 2 * side - 12) // 4, even(tall / 2)
                self.places = {n: (side + i * (wide + 4), max(2, top - 6), wide, high)
                               for i, n in enumerate(names)}
                self.small = (self.app.fam, -11)
            else:                   # two rows, beside the middle of the clock
                wide, high, y = 88, 28, top + tall // 2 - 30
                self.places = {n: (w - 20 - (2 - i % 2) * wide - (1 - i % 2) * 8,
                                   y + i // 2 * 32, wide, high)
                               for i, n in enumerate(names)}
                self.small = (self.app.fam, 10)
            self.app.minute = None
            self.app.show_time()
            self.draw()

        def show(self, hours, minutes, date):
            """New digits. Drawn as pictures, to make them slimmer than the font."""
            self.itemconfigure("date", text=date)
            self.delete("time")
            x, top, _, low = self.digits
            half, colon = self.parts
            if self.slim == 1:
                y = low - self.big.metrics("ascent")
                for at, anchor, text, tag in (
                        (x, "nw", hours, "h"), (x + half + colon // 2, "n", ":", "colon"),
                        (x + half + colon, "nw", minutes, "m")):
                    self.create_text(at, y, anchor=anchor, font=self.big, fill=CLOCK,
                                     text=text, tags=("time", tag))
            else:
                self.numbers, k = [], 6
                font = ImageFont.truetype(digit_file(), self.px * k)
                edge, high = 4, low - top + 8           # round digits stick out a little
                for at, wide, text, tag in ((0, half, hours, "h"), (half, colon, ":", "colon"),
                                            (half + colon, half, minutes, "m")):
                    a = x + round(at * self.slim)
                    b = x + round((at + wide) * self.slim)
                    m = Image.new("L", ((wide + 2 * edge) * k, high * k), 0)
                    ImageDraw.Draw(m).text(((edge + wide / 2) * k, (low - top + 4) * k), text,
                                           font=font, fill=255, anchor="ms")
                    size = (b - a + 2 * edge, high)
                    im = Image.new("RGBA", size, CLOCK)
                    im.putalpha(m.resize(size, Image.BOX))
                    self.numbers.append(ImageTk.PhotoImage(im))
                    self.create_image(a - edge, top - 4, anchor="nw", image=self.numbers[-1],
                                      tags=("time", tag))
            self.tag_raise("set")

        def blink(self, on):
            self.itemconfigure("colon", state="normal" if on else "hidden")

        def set(self, on, grey):
            """Which buttons are on, and which have no effect now."""
            if (on, grey) == (self.on, self.grey):
                return
            new = [n for n in on if on[n] and not self.on[n]]
            first, self.on, self.grey = not any(self.on.values()), on, grey
            if new and not first:
                bounce(self, lambda t: self.draw((new[-1], grow(t))))
            else:
                self.draw()

        def draw(self, pop=(None, 1)):
            """The setting buttons. In Snap only while the mouse is here."""
            self.delete("set")
            if not self.places or self.snap and not self.since:
                return
            if self.snap:           # a thin edge keeps them apart from the digits
                (x, y, w, h), last = self.places["Default"], self.places["Snap"]
                self.create_rectangle(x - 2, y - 2, last[0] + w + 2, y + h + 3, fill=BG,
                                      width=0, tags="set")
            for name, (x, y, w, h) in self.places.items():
                fill, ink = (GREEN if self.on[name] else GREY_TOP if name in self.grey
                             else DARK)
                scaled(self, x, y, w, h, 10 if self.snap else h // 2, fill,
                       min(1.04, pop[1]) if name == pop[0] else 1, "set")
                words = name.split() if self.snap else [name]
                for i, word in enumerate(words):
                    write(self, x + w // 2, y + h // 2 + 13 * i - 13 * (len(words) - 1) // 2,
                          word, self.small, ink, tags="set")

        def hide(self):
            self.since = 0
            self.draw()

        def gone(self):
            """A click on a window behind others also reports "left": look again."""
            if self.since and not self.app.pointer_in(self):
                self.hide()

        def where(self, x, y):
            """Name of a button, "clock", or nothing."""
            for name, (left, top, w, h) in self.places.items():
                if left <= x <= left + w and top <= y <= top + h:
                    return name
            if self.snap and self.places and y <= top + h + 2:
                return ""           # between the buttons: not a click on the clock
            left, top, right, low = self.digits
            return "clock" if left <= x <= right and top <= y <= low else ""

        def moved(self, e):
            if not self.since:
                self.since = time.time()
                if self.snap:
                    self.draw()
            name = self.where(e.x, e.y)
            self.configure(cursor="hand2" if name and name not in self.grey else "")

        def clicked(self, e):
            seen, name = self.since, self.where(e.x, e.y)
            self.moved(e)
            if name == "clock":
                self.hide()
                self.app.power()
            elif name and (not self.snap or seen and time.time() - seen > 0.25):
                # A touch screen "moves" and clicks at once: first show the buttons.
                self.commands[name]()

    def greys(back):
        """The colours of something that cannot be used, on this background."""
        return GREY_WHITE if back == DAY_CARDS[White]["card"] else GREY

    class Switch(tk.Canvas):
        """On/off switch with its state written inside. Green means on."""

        def __init__(self, master, command, pal, font, wide=0):
            self.font = font
            self.h = even(font_of(font).metrics("linespace") + 8)
            self.w = wide or even(self.h * 2.5)
            super().__init__(master, width=self.w, height=self.h, bg=pal.card,
                             takefocus=1, highlightthickness=2,
                             highlightbackground=pal.card,
                             highlightcolor=pal.ink, cursor="hand2")
            self.command, self.value, self.waiting, self.grey = command, None, False, False
            for ev in ("<Button-1>", "<space>", "<Return>"):
                self.bind(ev, self.click)
            self.draw()

        def click(self, _):
            self.focus_set()
            if not self.waiting:
                self.command(not self.value)

        def set(self, value, waiting=False, grey=False):
            if (value, waiting, grey) == (self.value, self.waiting, self.grey):
                return
            old, self.value, self.waiting, self.grey = self.value, value, waiting, grey
            if old is not None and value is not None and bool(old) != bool(value):
                bounce(self, self.draw)
            elif not getattr(self, "moving", 0):
                self.draw()

        def draw(self, t=None):
            self.delete("all")
            on, w, h = self.value, self.w, self.h
            fill, ink = (greys(self["bg"]) if self.grey
                         else (WAIT_ON if on else WAIT_OFF) if self.waiting
                         else GREEN if on else DARK)
            scaled(self, 2, 2, w, h, h // 2, fill, min(1.04, grow(t)))
            at = spring(t) if on else 1 - spring(t)
            dot = h - 6
            x = round(min(w - dot, max(4, 5 + (w - h) * at)))
            box(self, x, 5, dot, dot, dot // 2, ink if self.grey else KNOB)
            rest = 5 + (w - h if on else 0)     # the word: middle of the free part
            mid = (8 + rest) // 2 if on else (rest + dot + w - 4) // 2
            write(self, mid, 2 + h // 2, "..." if self.waiting else "?" if on is None
                  else "On" if on else "Off", self.font, ink)

    class Bar(tk.Canvas):
        """One rectangle with choices next to each other; the chosen one is green."""

        def __init__(self, master, choices, now, command, font, wide=450, high=28):
            super().__init__(master, width=wide, height=high, bg=Black.card, takefocus=1,
                             highlightthickness=2, highlightbackground=Black.card,
                             highlightcolor=Black.ink)
            self.choices, self.now, self.command = choices, now, command
            self.font, self.w, self.h, self.grey = font, wide, high, False
            self.bind("<Button-1>", lambda e: self.pick((e.x - 2) * len(choices) // wide))
            self.bind("<Left>", lambda e: self.pick(self.index() - 1))
            self.bind("<Right>", lambda e: self.pick(self.index() + 1))
            self.bind("<Motion>", lambda e: self.configure(
                cursor="" if self.grey else "hand2"))
            self.draw()

        def index(self):
            return [v for v, _ in self.choices].index(self.now)

        def pick(self, i):
            self.focus_set()
            if self.grey or not 0 <= i < len(self.choices) or i == self.index():
                return
            old, self.now = self.index(), self.choices[i][0]
            bounce(self, lambda t: self.draw(old + (i - old) * spring(t)))
            self.command(self.now)

        def set_grey(self, grey):
            if grey != self.grey:
                self.grey = grey
                self.draw()

        def draw(self, at=None):
            self.delete("all")
            n, w, h = len(self.choices), self.w, self.h
            one, at = w / n, self.index() if at is None else at
            fill, ink = GREY if self.grey else GREEN
            self.create_rectangle(2, 2, 1 + w, 1 + h, fill=lit("#1c2220"), outline=lit("#56625e"))
            for i in range(1, n):
                x = 2 + round(one * i)
                self.create_line(x, 3, x, h + 1, fill=lit("#3a4744"))
            a, b = max(0, round(one * at)), min(w, round(one * (at + 1)))
            self.create_rectangle(2 + a, 2, 2 + b, 2 + h, fill=fill, width=0)
            for i, (_, text) in enumerate(self.choices):
                write(self, 2 + round(one * (i + 0.5)), 2 + h // 2, text, self.font,
                      GREY[1] if self.grey else ink if abs(i - at) < 0.5 else Black.ink)

    class Round(tk.Canvas):
        """Round button with a word, an X (text "x") or a waste bin. Dark red under the mouse."""

        def __init__(self, master, command, font=None, text="", wide=24):
            super().__init__(master, width=wide, height=24, bg=Black.card, takefocus=1,
                             highlightthickness=2, highlightbackground=Black.card,
                             highlightcolor=Black.ink)
            self.text, self.font, self.w = text, font, wide
            self.command, self.grey, self.over = command, False, False
            for ev in ("<Button-1>", "<space>", "<Return>"):
                self.bind(ev, self.click)
            for ev, over in (("<Enter>", True), ("<Leave>", False)):
                self.bind(ev, lambda e, over=over: self.hover(over))
            self.draw()

        def hover(self, over):
            self.over = over
            self.draw()

        def click(self, _):
            if not self.grey:
                bounce(self, self.draw)
                self.command()

        def set_grey(self, grey):
            if grey != self.grey:
                self.grey = grey
                self.draw()

        def draw(self, t=None):
            self.delete("all")
            fill, ink = GREY if self.grey else DARK
            if self.over and not self.grey:
                fill = lit("#7c3b24")
            self.configure(cursor="" if self.grey else "hand2")
            scaled(self, 2, 2, self.w, 24, 12, fill, min(1.04, grow(t)))
            if self.text == "x":
                cross(self, 14, 14, ink)
                return
            if self.text:
                write(self, 2 + self.w // 2, 14, self.text, self.font, ink)
                return
            for x, y, w, h, c in ((10, 5, 4, 1, ink), (6, 7, 12, 2, ink), (7, 10, 10, 9, ink),
                                  (9, 11, 1, 6, fill), (11, 11, 2, 6, fill),
                                  (14, 11, 1, 6, fill)):
                self.create_rectangle(2 + x, 2 + y, 2 + x + w, 2 + y + h, fill=c, width=0)

    class Tile(tk.Canvas):
        """One story: the photo fills the tile, with the words on top of it."""
        EDGE = 40
        DARK = "#161e1c"

        def __init__(self, app, master, w, h, lines, first, last):
            super().__init__(master, width=w, height=h, bg=lit(self.DARK), highlightthickness=0)
            self.app, self.w, self.h, self.lines = app, w, h, lines
            self.first, self.last = first, last
            self.item, self.text, self.number = None, None, ""
            self.zone, self.keep, self.boxes = "", {}, {}
            self.bind("<Motion>", self.moved)
            self.bind("<Leave>", self.left)
            self.bind("<Button-1>", self.clicked)

        def show(self, item, number=""):
            self.item, self.text, self.number = item, None, number
            self.draw()

        def say(self, text):
            self.item, self.text = None, text
            self.draw()

        def draw(self):
            self.delete("all")
            self.boxes = {}
            app, w, h, item = self.app, self.w, self.h, self.item
            hover = app.pointer_in(app.news_box)
            self.configure(bg=lit(self.DARK) if item or self.text else BG)
            if item:
                self.story(item, hover)
            elif self.text:
                self.create_text(10, h - 10, anchor="sw", width=w - 20, text=self.text,
                                 fill=lit("#ffffff"), font=(app.fam, 10, "bold"))
            if self.last and (hover or self.text) or self.first and self.text:
                self.sources()
            if self.last and hover and item:
                self.play()
            self.glow()

        def play(self, t=None):
            """Runs or stands still: always in the middle, the same share of the box."""
            z, x, y = even(min(self.w, self.h) * 60 / 267), self.w // 2, self.h // 2
            player(self, x, y, z, not self.app.paused, not self.app.can_turn(1), t)
            self.boxes["play"] = (x - z // 2, y - z // 2, x + z // 2, y + z // 2)

        def story(self, item, hover):
            app, w, h = self.app, self.w, self.h
            bold, small = (app.fam, 10, "bold"), (app.fam, 8)
            photo = app.photos.get(item["photo"])
            plain_text = photo is False and not (item["photo"] and not app.photos.Image)
            title = app.clip(item["title"], bold, w - 20, self.lines)
            tall = font_of(bold).metrics("linespace") * (title.count("\n") + 1)
            if photo:
                self.keep["photo"] = app.photos.compose(
                    photo, w, h, tall + 14, app.news.layout, self)
                self.create_image(0, 0, anchor="nw", image=self.keep["photo"])
            room = w - 20 - (74 if self.last and hover else 0)
            y = 7
            t = self.create_text(10, y, anchor="nw", fill=lit("#ffffff"), font=bold,
                                 text=app.clip(item["by"], bold, room, 1))
            self.boxes["name"] = self.bbox(t)
            y = self.bbox(t)[3]
            when = ago(item["time"]) if item["time"] else ""
            if item["new"]:
                t = self.create_text(10, y, anchor="nw", text="NEW", font=(app.fam, 8, "bold"),
                                     fill=GREEN[0])
                when = "   " + when
            t = self.create_text(self.bbox(t)[2] if item["new"] else 10, y, anchor="nw",
                             text="   ".join(x for x in (when, self.number) if x.strip()),
                             fill=lit("#d7e0dc"), font=small)
            if plain_text:
                self.words(item, self.bbox(t)[3] + 7)
                return
            if photo is None or item["photo"] and not app.photos.Image:
                self.create_text(10, h // 2, anchor="w", width=w - 20, fill=lit("#a3b1ac"),
                                 font=small, text="Loading photo..." if app.photos.Image else
                                 "For photos run:\nsudo apt install -y python3-pil.imagetk")
            self.create_text(10, h - 9, anchor="sw", text=title, fill=lit("#ffffff"), font=bold)

        def words(self, item, y):
            """No photo: a larger title and the body text, from the top."""
            snap = self.app.snapped
            for text, font, ink, most in (
                    (item["title"], (self.app.fam, 13 if snap else 12, "bold"), lit("#ffffff"),
                     self.lines),
                    (item.get("text", ""), (self.app.fam, 11 if snap else 10), lit("#c3cdc9"),
                     8 if snap else 3)):
                most = min(most, (self.h - y - 6) // font_of(font).metrics("linespace"))
                if text and most > 0:
                    t = self.create_text(10, y, anchor="nw", fill=ink, font=font,
                                         text=self.app.clip(text, font, self.w - 20, most))
                    y = self.bbox(t)[3] + 5

        def sources(self):
            f = (self.app.fam, 8)
            wide, w = even(font_of(f).measure("Settings") + 20), self.w
            box(self, w - wide - 7, 7, wide, 20, 10, DARK[0])
            write(self, w - 7 - wide // 2, 17, "Settings", f, DARK[1])
            self.boxes["sources"] = (w - wide - 9, 3, w, 30)

        def glow(self):
            """A soft light at the edge under the mouse: a click there turns the page."""
            self.delete("glow")
            if self.zone not in ("prev", "next"):
                return
            left, e = self.zone == "prev", self.EDGE
            x = 0 if left else self.w - e
            if self.app.photos.Image:
                self.keep["glow"] = self.app.photos.light(e, self.h, left, self)
                self.create_image(x, 0, anchor="nw", image=self.keep["glow"], tags="glow")
            else:
                self.create_rectangle(x, 0, x + e, self.h, fill="#ffffff", outline="",
                                      stipple="gray25", tags="glow")

        def where(self, x, y):
            for name in ("sources", "name", "play"):
                b = self.boxes.get(name)
                if b and b[0] <= x <= b[2] and b[1] <= y <= b[3]:
                    return name
            if self.first and x < self.EDGE and self.app.can_turn(-1):
                return "prev"
            if self.last and x >= self.w - self.EDGE and self.app.can_turn(1):
                return "next"
            return "photo" if self.item else ""

        def moved(self, e):
            zone = self.where(e.x, e.y)
            last = self.app.tiles[-1]
            if "sources" not in last.boxes:
                last.draw()
            if zone != self.zone:
                self.zone = zone
                self.configure(cursor="hand2" if zone else "")
                self.glow()

        def left(self, _):
            self.zone = ""
            self.glow()
            self.after(80, self.gone)

        def gone(self):
            app = self.app
            if not app.pointer_in(app.news_box) and "sources" in app.tiles[-1].boxes:
                app.tiles[-1].draw()

        def clicked(self, e):
            app, zone = self.app, self.where(e.x, e.y)
            if zone == "sources":
                app.news_settings()
            elif zone == "play":
                if app.can_turn(1):
                    app.paused = not app.paused
                    app.news_left = app.news.seconds
                    bounce(self, lambda t: self.play(t) if "play" in self.boxes else None)
            elif zone == "name":
                app.next_site()
            elif zone in ("prev", "next"):
                app.turn_page(-1 if zone == "prev" else 1)
            elif zone == "photo":
                app.expand(self.item)

    class Viewer:
        """The large view: one photo, as big as the free part of the screen allows."""

        def __init__(self, app, item):
            self.app, self.items = app, app.stories()
            self.i = next((i for i, h in enumerate(self.items) if h["link"] == item["link"]), 0)
            w = self.w = tk.Toplevel(app.root, bg="#0e1211")
            w.withdraw()
            w.overrideredirect(True)
            _, _, x, y, aw, ah = app.desk.area()
            if app.snapped:             # leave the panel in sight
                aw = min(aw, app.root.winfo_rootx() - app.desk.frame()[0] - x)
            self.wide, self.high = aw, ah
            self.c = tk.Canvas(w, width=aw, height=ah, bg="#0e1211", highlightthickness=0)
            self.c.pack()
            self.boxes, self.big, self.turn, self.keep = {}, None, 0, None
            self.running, self.left = False, 0      # stands still until play
            for key, f in (("<Escape>", self.close), ("<Left>", lambda e: self.go(-1)),
                           ("<Right>", lambda e: self.go(1)), ("<space>", lambda e: self.go(1)),
                           ("<Up>", lambda e: self.scroll(-1)),
                           ("<Down>", lambda e: self.scroll(1)),
                           ("t", lambda e: self.words())):
                w.bind(key, f)
            self.c.bind("<Button-1>", self.clicked)
            self.c.bind("<Motion>", lambda e: self.c.configure(
                cursor="hand2" if self.where(e) in self.actions() else ""))
            w.scroll_target = self          # the wheel arrives in yview_scroll
            w.geometry("%dx%d+%d+%d" % (aw, ah, x, y))
            w.deiconify()
            w.attributes("-topmost", True)
            w.lift()
            w.focus_force()
            self.load()

        # App.wheel treats the view like a canvas.
        def bbox(self, _):
            return 0, 0, 0, 1

        def winfo_height(self):
            return 0

        def yview_scroll(self, n, _):
            if self.extra:
                self.scroll(1 if n > 0 else -1)
            else:
                self.go(1 if n > 0 else -1)

        def close(self, _=None):
            self.turn += 1
            self.app.viewer = None
            self.w.destroy()
            self.app.draw_news()

        def go(self, step):
            self.i = (self.i + step) % len(self.items)
            self.left = self.app.news.seconds
            self.load()

        def play(self):
            """The next stories come by themselves, or stand still again."""
            self.running, self.left = not self.running, self.app.news.seconds
            self.draw()

        def second(self):
            if self.running and not self.app.dark:
                self.left -= 1
                if self.left <= 0:
                    self.go(1)

        def load(self):
            app, item = self.app, self.items[self.i]
            self.turn += 1
            turn, self.offset, self.extra = self.turn, 0, 0
            can = bool(app.photos.Image and item["photo"])
            self.big, self.final = app.photos.get(item["photo"]) or None, not can
            self.draw()
            app.mark([item], True)
            if not can:
                return

            def work():
                im = app.photos.load(item["photo"], 1536, (2400, 12000))
                app.q.put(("call", lambda: ready(im)))

            def ready(im):
                if self.turn == turn:
                    self.big, self.final = im or self.big, True
                    self.draw()
            threading.Thread(target=work, daemon=True).start()

        def actions(self):
            return {"prev": lambda: self.go(-1), "next": lambda: self.go(1),
                    "site": self.visit, "title": self.visit,
                    "text": self.words, "close": self.close, "play": self.play}

        def visit(self):
            """To the website; this view would hide the browser, so it closes."""
            self.close()
            self.app.open_link(self.items[self.i]["link"])

        def words(self):
            """Body text on or off; remembered."""
            news = self.app.news
            news.body = not news.body
            news.save(look=False)
            self.draw()

        def scroll(self, step):
            if self.extra:
                self.offset = max(0, min(self.extra, self.offset + step * 120))
                self.draw()

        def draw(self):
            c, app, item = self.c, self.app, self.items[self.i]
            c.delete("all")
            self.boxes = {}
            photo = None
            # The photo gets all of the room; words and buttons lie on top of it.
            top, room, left, right = 66, self.high - 86, 50, self.wide - 50
            if self.big:
                photo = self.picture()
            elif self.final or not self.has_photo(item):
                self.page(item, top, room)
            else:
                c.create_text(self.wide // 2, top + room // 2, fill="#a3b1ac", font=(app.fam, 12),
                              text="Loading photo...")
                self.caption(item, left, top + room, min(right - left, 1200))
            t = c.create_text(left, 14, anchor="nw", text=item["by"], fill="#ffffff",
                              font=(app.fam, 13, "bold"))
            c.create_text(left, c.bbox(t)[3], anchor="nw", fill="#bec8c4", font=(app.fam, 10),
                          text="%s   %d/%d" % (ago(item["time"]) if item["time"] else "",
                                               self.i + 1, len(self.items)))
            f, x = (app.fam, 11), right
            for name, text in (("close", "Close"), ("site", "Open site"), ("text", "Text"),
                               ("next", "\u25b6"), ("play", "Play" if self.running else "Pause"),
                               ("prev", "\u25c0")):
                wide = even(font_of(f).measure("Pause" if name == "play" else text) + 34)
                grey = (name in ("prev", "play", "next") and len(self.items) < 2
                        or name == "text" and not item.get("text"))
                fill, ink = (GREY if grey else GREEN if name == "text" and app.news.body
                             or name == "play" and self.running
                             else DARK)
                box(c, x - wide, 16, wide, 34, 17, fill)
                write(c, x - wide // 2, 33, text, f, ink)
                if not grey:
                    self.boxes[name] = (x - wide, 14, x, 52)
                x -= wide + 10
            if photo:
                self.boxes["photo"] = photo     # last: the words on it count first

        def picture(self):
            """Draw the photo with its title and text. Returns its place."""
            c, app, im, item = self.c, self.app, self.big, self.items[self.i]
            # A thumbnail shown while loading takes the size of the final photo.
            limit = 4 if self.final else 9
            scale = min(self.wide / im.width, self.high / im.height, limit)
            if im.height > 2 * im.width and im.width * scale < 480:
                scale = min(700 / im.width, limit, 14000 / im.height)
            w, h = max(1, round(im.width * scale)), max(1, round(im.height * scale))
            self.extra = max(0, h - self.high)
            self.offset = min(self.offset, self.extra)
            see = min(self.high, h)
            part = im.resize((w, see), app.photos.Image.LANCZOS, box=(
                0, self.offset / scale, im.width,
                min(im.height, (self.offset + see) / scale)))
            x, y = (self.wide - w) // 2, (self.high - see) // 2
            # On a narrow photo the words may be wider than the photo itself.
            wide = min(max(w, 620), self.wide - 60)
            left = (self.wide - wide) // 2 + 20
            words = self.caption(item, left, y + see - 16, min(wide - 40, 1200))
            app.photos.fade(part, words + 80)
            if y < 80:
                app.photos.fade(part, 110 - y, top=True)
            self.keep = app.photos.ImageTk.PhotoImage(part, master=app.root)
            c.tag_lower(c.create_image(x, y, anchor="nw", image=self.keep))
            if self.extra:
                bar = max(30, see * see // h)
                pos = y + (see - bar) * self.offset // self.extra
                c.create_rectangle(x + w + 6, pos, x + w + 11, pos + bar,
                                   fill="#a3b1ac", outline="")
            return x, y, x + w, y + see

        def caption(self, item, x, bottom, wide):
            """Title and body text, upwards from `bottom`. Returns their height."""
            c, app, y = self.c, self.app, bottom
            bold, small = (app.fam, 15, "bold"), (app.fam, 12)
            if app.news.body:
                text = item.get("text") or "This feed gives no text for this story."
                t = c.create_text(x, y, anchor="sw", fill="#e3e9e6", font=small,
                                  text=app.clip(text, small, wide, 3))
                y = c.bbox(t)[1] - 6
            t = c.create_text(x, y, anchor="sw", fill="#ffffff", font=bold,
                              text=app.clip(item["title"], bold, wide, 3))
            self.boxes["title"] = c.bbox(t)
            return bottom - c.bbox(t)[1]

        def has_photo(self, item):
            return bool(self.app.photos.Image and item["photo"])

        def page(self, item, top, room):
            """No photo, or it did not load: large title and its text in the middle."""
            c, app, wide = self.c, self.app, min(self.wide - 160, 1000)
            big, small = (app.fam, 26, "bold"), (app.fam, 14)
            title, text = app.clip(item["title"], big, wide, 5), item.get("text", "")
            if app.news.body:
                text = app.clip(text, small, wide, 3) if text else (
                    "%s sends only titles here. Click the title to read the story." % item["by"])
            else:
                text = ""
            hint = "" if app.photos.Image or not item["photo"] else (
                "For photos run:  sudo apt install -y python3-pil.imagetk")
            x, spots = (self.wide - wide) // 2, []
            for words, font, ink in ((title, big, "#ffffff"), (text, small, "#c3cdc9"),
                                     (hint, small, "#a3b1ac")):
                if words:
                    spots.append(c.create_text(x, 0, anchor="nw", text=words, font=font,
                                               fill=ink))
            high = sum(c.bbox(t)[3] - c.bbox(t)[1] + 22 for t in spots) - 22
            y = top + max(0, (room - high) // 2)
            for t in spots:
                c.coords(t, x, y)
                y = c.bbox(t)[3] + 22
            self.boxes["title"] = c.bbox(spots[0])

        def where(self, e):
            for name, b in self.boxes.items():
                if b[0] <= e.x <= b[2] and b[1] <= e.y <= b[3]:
                    return name
            return ""

        def clicked(self, e):
            name = self.where(e)
            if e.y < 60 and not name:
                return              # beside or on a grey button
            if name != "photo":         # outside everything: close
                self.actions().get(name, self.close)()

    class App:
        def __init__(self):
            self.root = root = tk.Tk(className="ZigbeePanel")
            root.minsize(*SMALLEST)
            root.configure(bg=BG)
            fams = set(tkfont.families())
            fam = next((f for f in ("Noto Sans", "Cantarell", "DejaVu Sans")
                        if f in fams), "TkDefaultFont")
            blank = tkfont.Font(family="Sans", size=9, weight="bold").measure("\u00a0")
            root.title("\u00a0" * round(TITLE_SHIFT / max(1, blank)) + APP)
            self.fam, self.snapped = fam, False
            self.scale(1)
            root.option_add("*Font", self.f["n"])
            st = ttk.Style()
            st.theme_use("clam")
            st.configure(".", background=CARD, foreground=INK, font=self.f["n"])
            st.configure("TButton", padding=(12, 6))
            st.configure("Go.TButton", background=ON, foreground="white")
            st.map("Go.TButton", background=[("disabled", OFF), ("active", "#096846")],
                   foreground=[("disabled", "white")])

            self.style()
            self.q = Mail()
            root.tk.createfilehandler(self.q.out, tk.READABLE, self.pump)
            self.broker = None
            self.devices, self.early, self.sig = {}, {}, None
            self.views, self.pending = {}, {}
            self.since = {}   # (device, property) -> [value, start, exact, before]
            self.clocks = {}
            self.motors, self.motor_saved = self.load_motors(), time.time()
            self.motor_icons = {}
            self.night, self.pump_limit = "off", 30     # chosen in Settings
            self.detail = None
            self.desk = Desktop(root)
            self.on_top = False
            self.placed = self.strip = self.fitting = self.most = None
            self.mode, self.custom = "default", None   # last chosen size; saved size
            self.connected, self.bridge = False, None
            self.build()
            root.protocol("WM_DELETE_WINDOW", self.quit)
            self.conf = dict(DEFAULTS)
            try:
                with open(CONF) as f:
                    self.conf.update(json.load(f))
                ready = os.path.exists(KEY)
            except (OSError, ValueError):
                ready = False
            self.ticks = self.said = 0
            root.after(5000, self.tick)
            self.second()
            root.bind("<Configure>", self.window_changed)
            try:
                with open(WINDOW) as f:
                    was = json.load(f)
            except (OSError, ValueError):
                was = {}
            if not isinstance(was, dict):
                was = {}
            if was.get("night") in NIGHTS:
                self.night = was["night"]
            if was.get("pump") in PUMP_LIMITS:
                self.pump_limit = was["pump"]
            self.look_at_clock()
            size = was.get("custom")
            if (isinstance(size, list) and len(size) == 2
                    and all(isinstance(n, int) and 0 < n < 20000 for n in size)):
                self.custom = tuple(size)
                if was.get("mode") == "custom":
                    self.mode = "custom"
            root.geometry("%dx%d" % self.chosen())
            root.after(300, lambda: self.desk.dress(APP))
            if was.get("on_top"):
                self.on_top = True
                root.attributes("-topmost", True)
            if was.get("snap"):
                root.after(400, self.toggle_snap)
            if ready:
                self.connect()
            else:
                root.after(200, self.login)

        # ---- colours: day and night
        def style(self):
            st = ttk.Style()
            back = lit("#1c2220")
            st.configure("Dark.TButton", background=back, foreground=Black.ink,
                         bordercolor=lit("#56625e"), lightcolor=back, darkcolor=back)
            st.configure("TEntry", fieldbackground="#39423f" if NIGHT else "#ffffff",
                         foreground="#d3d9d6" if NIGHT else INK,
                         insertcolor="#d3d9d6" if NIGHT else INK)
            st.map("Dark.TButton", background=[("disabled", back), ("active", lit("#2e3734"))],
                   foreground=[("disabled", GREY[1])])

        def look_at_clock(self):
            """Change the colours when the night begins or ends."""
            night = is_night(self.night, datetime.now().hour)
            if night == NIGHT:
                return
            use_colours(night)
            self.style()
            self.motor_icons = {}
            for w in (self.root, self.wrap, self.canvas, self.grid, self.news_box):
                w.configure(bg=BG)
            self.empty.configure(bg=BG, fg=CLOCK)
            self.header()
            self.news_shape = None              # new tiles
            detail, settings = self.detail and self.detail["name"], self.news_win
            if self.devices or self.snapped:
                self.rebuild()
            if not self.snapped:
                self.plan_news()
            if detail:
                self.open_detail(detail)
            if settings and settings.winfo_exists():
                left, _, top, _ = self.desk.frame()
                x, y = settings.winfo_rootx() - left, settings.winfo_rooty() - top
                settings.destroy()
                self.news_settings((x, y))

        def motor_icon(self, kind, colour=None):
            """The motor picture; at night softer, on an orange card white."""
            key = (kind, colour)
            if key not in self.motor_icons:
                if Image and (NIGHT or colour):
                    im = Image.open(io.BytesIO(base64.b64decode(MOTOR[kind]))).convert("RGBA")
                    if colour:
                        flat = Image.new("RGBA", im.size, colour)
                        flat.putalpha(im.getchannel("A"))
                        im = flat
                    else:
                        r, g, b, a = im.split()
                        im = Image.merge("RGBA", [c.point(lambda v: v * 68 // 100)
                                                  for c in (r, g, b)] + [a])
                    self.motor_icons[key] = ImageTk.PhotoImage(im)
                else:
                    self.motor_icons[key] = tk.PhotoImage(data=MOTOR[kind])
            return self.motor_icons[key]

        # ---- layout
        def build(self):
            self.banner = tk.Label(self.root, bg=WARN, fg="white", anchor="w",
                                   padx=20, pady=8, justify="left")
            wrap = self.wrap = tk.Frame(self.root, bg=BG)
            wrap.pack(fill="both", expand=True)
            self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0)
            self.bar = ttk.Scrollbar(wrap, command=self.canvas.yview)
            self.canvas.configure(yscrollcommand=self.scrolled)
            self.canvas.pack(side="left", fill="both", expand=True)
            self.grid = tk.Frame(self.canvas, bg=BG)
            self.win = self.canvas.create_window(12, 0, window=self.grid, anchor="nw")
            self.grid.bind("<Configure>", self.plan_news)
            self.grid.bind("<Configure>", lambda e: self.canvas.configure(
                scrollregion=(0, 0) + self.canvas.bbox("all")[2:]), add="+")
            self.canvas.bind("<Configure>", self.resized)
            for ev, d in (("<Button-4>", -1), ("<Button-5>", 1)):
                self.root.bind_all(ev, lambda e, d=d: self.wheel(e, d))
            self.empty = tk.Label(self.grid, bg=BG, fg="#000000", text="",
                                  pady=60)
            self.empty.grid(row=0, column=0, columnspan=12)
            self.top = None
            self.news_box = tk.Frame(self.root, bg=BG)
            self.news_items, self.news_win, self.count = [], None, 0
            self.paused = False     # the news stands still until play; not saved
            self.trail = []         # "Shown": the pages that were turned, to go back
            self.dark = False       # Screen off is active
            self.news_page, self.news_only, self.news_left = 0, None, 10
            self.photos = Photos(lambda url: self.q.put(("photo", url)))
            self.photos.start()
            self.tiles, self.news_shape, self.news_plan, self.viewer = [], None, None, None
            self.news = News(self.q)
            self.news.tidy = self.photos.tidy
            self.news.start()
            self.header()

        def scale(self, k):
            """Set the text sizes. Snap uses a smaller k until all cards fit."""
            snap = self.snapped

            def pt(n):
                return max(6, round(n * k / 0.76)) if snap else n
            fam = self.fam
            self.k = k
            # h: device name, n: labels, w: On/Off, b: values, s: small third row
            self.f = {"h": (fam, pt(12 if snap else 13), "bold"), "n": (fam, pt(11)),
                      "w": (fam, pt(10)), "b": (fam, pt(10 if snap else 11), "bold"),
                      "s": (fam, pt(9)), "t": (fam, pt(18), "bold")}

        def header(self):
            """Clock and settings. Made again when the layout changes."""
            if self.top:
                self.top.destroy()
            self.minute = None
            self.top = self.face = Clock(self, self.root)
            self.face.pack(fill="x", before=self.wrap)
            self.show_settings()

        def show_time(self):
            now = datetime.now()
            self.face.blink(now.second % 2 == 0)
            if now.minute != self.minute and self.face.digits[3]:
                self.minute = now.minute
                self.face.show(now.strftime("%H"), now.strftime("%M"), now.strftime(
                    "%a, {} %b %Y" if self.snapped else "%A, {} %B %Y").format(
                        "%02d" % now.day if self.snapped else now.day))
                self.face.blink(now.second % 2 == 0)

        def second(self):
            """Everything that changes every second."""
            self.root.after(1010 - datetime.now().microsecond // 1000, self.second)
            self.show_time()
            self.look_at_clock()
            self.count_motors()
            self.watch_motors()
            self.tick_clocks()
            self.live_news()

        def power(self):
            """Round buttons under the clock. A click anywhere else closes them."""
            w, h, dark, light = 200, 208, "#1f2826", "#3a4744"
            m = tk.Canvas(self.root, width=w, height=h, bg=dark, highlightthickness=0)

            def close(_=None):
                m.grab_release()
                m.destroy()

            def outside(e):
                if not (0 <= e.x < w and 0 <= e.y < h):
                    close()
            m.pictures = []
            for i, (kind, text) in enumerate((("power", "Power off"), ("reboot", "Reboot"),
                                              ("logout", "Log out"), ("screen", "Screen off"))):
                x, y = 55 + 90 * (i % 2), 46 + 94 * (i // 2)
                ring = "ring" + kind
                box(m, x - 33, y - 33, 66, 66, 33, light, ring)
                m.itemconfigure(ring, state="hidden")
                pic = tk.PhotoImage(data=ICONS[kind])
                m.pictures.append(pic)
                m.create_image(x, y, image=pic, tags=kind)
                m.create_text(x, y + 42, text=text, fill="#ffffff", font=(self.fam, 9),
                              tags=kind)
                m.tag_bind(kind, "<Enter>", lambda e, r=ring: (
                    m.itemconfigure(r, state="normal"),
                    m.configure(cursor="hand2")))
                m.tag_bind(kind, "<Leave>", lambda e, r=ring: (
                    m.itemconfigure(r, state="hidden"), m.configure(cursor="")))
                m.tag_bind(kind, "<Button-1>", lambda e, t=text: (close(), self.act(t)))
            m.bind("<Button-1>", outside)
            m.bind("<Escape>", close)
            self.root.update_idletasks()
            y = self.face.winfo_rooty() + self.face.digits[3] - self.root.winfo_rooty()
            x = self.face.winfo_rootx() + self.face.winfo_width() // 2 - self.root.winfo_rootx()
            behind = self.behind(x - w // 2, y + 6, w, h)
            if behind:              # smooth corners: the panel itself shows through them
                m.behind = behind
                m.configure(bg=BG)
                m.create_image(0, 0, anchor="nw", image=behind, tags="behind")
                box(m, 0, 0, w, h, 24, dark, "behind")
                m.tag_lower("behind")
            m.place(x=x, y=y + 6, anchor="n")
            m.update_idletasks()
            m.winfo_pointerxy()      # waits until the display knows the new window
            if not behind:
                self.desk.round_corners(m, w, h, 24)
            m.grab_set()
            m.focus_set()

        def behind(self, x, y, w, h):
            """A picture of this part of the panel, or None if that is not possible."""
            if not Image:
                return None
            try:
                from PIL import ImageGrab
                x, y = x + self.root.winfo_rootx(), y + self.root.winfo_rooty()
                im = ImageGrab.grab(bbox=(x, y, x + w, y + h), xdisplay="")
                return ImageTk.PhotoImage(im) if im.size == (w, h) else None
            except Exception:       # another kind of screen, or an old Pillow
                return None

        def screen_off(self):
            """Cover the screen in black, then switch the monitor off behind it.

            The mouse easily wakes a monitor, so it is switched off again until
            someone clicks, presses a key or really moves the mouse.
            """
            w = tk.Toplevel(self.root, bg="#000000", cursor="none")
            w.overrideredirect(True)
            sw, sh = self.desk.area()[:2]
            w.geometry("%dx%d+0+0" % (sw, sh))
            w.attributes("-topmost", True)
            done, start, began = threading.Event(), [], time.time()
            self.dark = True

            def xset(*args):
                return subprocess.run(["xset"] + list(args), capture_output=True, text=True,
                                      timeout=10, stdin=subprocess.DEVNULL)

            def work():
                was_off, tries, why = False, 0, ""
                try:
                    was_off = "DPMS is Disabled" in xset("q").stdout
                    done.wait(1)
                    while not done.is_set():
                        # A monitor that cannot be switched off just stays black.
                        if "Monitor is Off" not in xset("q").stdout:
                            tries += xset("dpms", "force", "off").returncode != 0
                            if tries >= 3:
                                break
                        done.wait(3)
                    done.wait()
                    if tries < 3:
                        xset("dpms", "force", "on")
                    if was_off:
                        xset("-dpms")
                except FileNotFoundError:
                    why = "xset is missing. Run:  sudo apt install -y x11-xserver-utils"
                except (OSError, subprocess.TimeoutExpired) as e:
                    why = str(e)
                done.wait()
                if why:
                    self.q.put(("call", lambda: self.say(
                        "The screen went black, but the monitor did not switch off: "
                        + why, 15000)))

            def wake(e):
                if time.time() - began < 0.8:
                    return
                if e.type == tk.EventType.Motion:
                    start.append((e.x_root, e.y_root))
                    if (abs(e.x_root - start[0][0]) + abs(e.y_root - start[0][1])) < 60:
                        return
                done.set()
                self.dark = False
                w.grab_release()
                w.destroy()
            for ev in ("<Button>", "<Key>", "<Motion>"):
                w.bind(ev, wake)
            w.update_idletasks()
            w.wait_visibility()
            try:
                w.grab_set_global()
            except tk.TclError:         # another program holds the mouse
                w.grab_set()
            w.focus_force()
            threading.Thread(target=work, daemon=True).start()

        def act(self, name):
            if name == "Screen off":
                self.root.after(50, self.screen_off)
                return
            self.news.save_read()

            def work():
                problem = run_action(name)
                if problem:
                    self.q.put(("call", lambda: self.say(problem, 10000)))
            threading.Thread(target=work, daemon=True).start()

        # ---- news
        def clip(self, text, font, width, lines):
            """Break text into at most `lines` lines; "..." marks what is left out."""
            f, out, line = font_of(font), [], ""
            for word in text.split():
                trial = (line + " " + word).strip()
                if f.measure(trial) <= width or not line:
                    line = trial
                    continue
                if len(out) == lines - 1:
                    line += "..."
                    break
                out.append(line)
                line = word
            out.append(line)
            while f.measure(out[-1]) > width and len(out[-1]) > 4:
                out[-1] = out[-1].rstrip(".")[:-1] + "..."
            return "\n".join(out)

        def pointer_in(self, w):
            px, py = self.root.winfo_pointerxy()
            return (w.winfo_ismapped() and 0 <= px - w.winfo_rootx() < w.winfo_width()
                    and 0 <= py - w.winfo_rooty() < w.winfo_height())

        def live_news(self):
            """Show the next stories now and then, but not under someone's mouse."""
            if not self.news_box.winfo_manager():
                return
            if self.viewer:
                self.viewer.second()
            if self.pointer_in(self.news_box) or self.viewer or self.paused:
                self.news_left = self.news.seconds
                return
            if self.shows() and (
                    self.dark or self.root.state() == "iconic"):
                return                  # nobody can see the stories now
            self.news_left -= 1
            if self.news_left <= 0:
                self.turn_page(1)

        def stories(self, why=""):
            """The stories to show, or those kept away as "video" or as "read"."""
            active = self.news.active()
            if self.news_only not in active:
                self.news_only = None
            return [h for h in self.news_items if (h["by"] == self.news_only
                    or self.news_only is None and h["by"] in active)
                    and self.hidden(h) == why]

        def hidden(self, h):
            if self.news.no_video and h["video"]:
                return "video"
            if h["id"] in self.news.gone:
                return "gone"
            return "read" if self.news.read_do != "keep" and self.news.was_read(h["id"]) else ""

        def shows(self):
            """A story counts as read as soon as it was in the news box."""
            return self.news.read_do != "keep" and self.news.read_when == "shown"

        def mark(self, items, opened=False):
            """These stories were read. The box goes on with the next one."""
            news = self.news
            if news.read_do == "keep":
                return
            old = self.stories()
            for h in items:
                news.mark(h["id"], opened)
                if news.read_do == "delete" and news.was_read(h["id"]):
                    news.drop(h["id"])
            left = {h["id"]: i for i, h in enumerate(self.stories())}
            page = min(self.news_page, len(old))
            self.news_page = next((left[h["id"]] for h in old[page:] + old[:page]
                                   if h["id"] in left), 0)
            if opened:
                news.save_read()
            self.show_status()

        def can_turn(self, step):
            if self.shows():
                return bool(self.trail if step < 0 else self.count)
            return self.count > len(self.tiles)

        def turn_page(self, step):
            n = len(self.stories())
            if step and self.shows():
                self.turn_shown(step)
            elif n > len(self.tiles):
                self.news_page = (self.news_page + step * len(self.tiles)) % n
            self.news_left = self.news.seconds
            self.draw_news()

        def turn_shown(self, step):
            """Forward: what was in the box is read. Back: the last page returns."""
            if step > 0:
                page = [t.item for t in self.tiles if t.item]
                if page:
                    if self.news.read_do == "hide":     # deleted ones cannot return
                        self.trail = self.trail[-19:] + [page]
                    self.mark(page)
            elif self.trail:
                page = self.trail.pop()
                for h in page:
                    self.news.unmark(h["id"])
                back = {h["id"] for h in page}
                self.news_page = next((i for i, h in enumerate(self.stories())
                                       if h["id"] in back), 0)
                self.show_status()

        def purge(self, names=None):
            """Remove the stories of these sites, or of all, for good."""
            self.news.purge(names)
            self.trail, self.news_page = [], 0
            self.draw_news()
            self.show_status()

        def next_site(self):
            """All sites, then each site by itself, then all sites again."""
            names = [None] + self.news.active()
            i = names.index(self.news_only) if self.news_only in names else 0
            self.news_only = names[(i + 1) % len(names)]
            self.news_page = 0
            self.turn_page(0)

        def plan_news(self, _=None):
            """Normal window: look again at the space below the cards, soon."""
            if not self.news_plan:
                self.news_plan = self.root.after(60, self.news_row)

        def news_row(self):
            """Normal window: a row of stories in the space below the cards."""
            self.news_plan = None
            if self.snapped:
                return
            wide = self.canvas.winfo_width() - 40
            top = self.wrap.winfo_y() + self.grid.winfo_reqheight() + 8
            free = self.root.winfo_height() - top - 16
            many = 4 if wide >= 1000 else 3
            if not self.views or free < 110 or wide < 500:
                self.news_box.place_forget()
                return
            one = (wide - 16 * (many - 1)) // many
            self.place_news(20, top, wide, min(free, round(one * 1.25)), many, 16, 2)

        def place_news(self, x, y, wide, high, many, gap, lines):
            shape = (wide, high, many, lines)
            self.news_box.place(x=x, y=y, width=wide, height=high)
            tk.Misc.lift(self.news_box)
            if shape != self.news_shape:
                self.news_shape = shape
                for t in self.tiles:
                    t.destroy()
                self.tiles, one = [], (wide - gap * (many - 1)) // many
                for i in range(many):
                    t = Tile(self, self.news_box, one, high, lines, i == 0, i == many - 1)
                    t.place(x=i * (one + gap), y=0)
                    self.tiles.append(t)
            self.draw_news()

        def draw_news(self):
            if not self.news_box.winfo_manager():
                return
            items, n = self.stories(), len(self.tiles)
            self.count = len(items)
            if not items:
                self.tiles[0].say("Press Settings to choose sites." if not self.news.active() else
                                  "Only video stories now, and those are hidden."
                                  if self.stories("video") else
                                  "No new stories now."
                                  if self.stories("read") or self.news.gone else
                                  "No stories yet." if self.news.status
                                  else "Loading news...")
            self.news_page = self.news_page % len(items) if items else 0
            for i, t in enumerate(self.tiles):
                if i < len(items):
                    k = (self.news_page + i) % len(items)
                    t.show(items[k], "%d/%d" % (k + 1, len(items)))
                elif i or items:
                    t.show(None)
            if len(items) > n:          # have the next photos ready in time
                for i in range(n, 2 * n):
                    self.photos.get(items[(self.news_page + i) % len(items)]["photo"], False)

        def photo_ready(self, url):
            for t in self.tiles:
                if t.item and t.item["photo"] == url:
                    t.draw()

        def expand(self, item):
            if not self.viewer:
                self.viewer = Viewer(self, item)

        def open_link(self, url):
            if url.startswith(("http://", "https://")):
                threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()

        def news_settings(self, place=None):
            """Window with the sites, the news settings, night mode and pump warning."""
            if self.news_win and self.news_win.winfo_exists():
                self.news_win.lift()
                return
            P, news = Black, self.news
            w = self.news_win = tk.Toplevel(self.root, bg=P.card, padx=22, pady=12)
            w.title("Settings")
            w.transient(self.root)
            w.resizable(False, False)
            w.bind("<Escape>", lambda e: w.destroy())
            body, bold, small = (self.fam, 10), (self.fam, 11, "bold"), (self.fam, 9)
            ttk.Style().configure("News.Dark.TButton", font=body, padding=(4, 3))
            table = tk.Frame(w, bg=P.card)
            table.pack(fill="x")
            self.news_status, self.greyed, hints = {}, [], []

            def label(parent, text, font=body, colour=None, **more):
                return tk.Label(parent, text=text, bg=P.card, fg=colour or P.ink, font=font,
                                pady=0, **more)

            def one(parent, s, row):
                """A site: name, waste bin, switch; your own sites also Remove."""
                mine = s.get("custom")
                name = label(parent, self.clip(s["name"], body, 98 if mine else 118, 1))
                name.grid(row=row, column=0, sticky="w")
                if mine:
                    Round(parent, lambda: ask(s), None, "x", 24).grid(
                        row=row, column=1, padx=0)
                can = Round(parent, lambda: self.purge([s["name"]]))
                can.grid(row=row, column=4)
                count = label(parent, "", small, P.muted, anchor="e")
                count.grid(row=row, column=3, sticky="e", padx=(6, 8))
                sync = label(parent, "", small, P.muted, anchor="w")
                sync.grid(row=row, column=2, sticky="w", padx=(8, 0))
                parent.columnconfigure(2, minsize=98)
                parent.columnconfigure(3, minsize=42)
                self.news_status[s["name"]] = (name, s, count, sync)
                self.greyed.append((can, lambda: not news.stored([s["name"]])))

                def flip(on):
                    s["on"] = on
                    sw.set(on)
                    news.save()
                    news.save_sync()
                    self.news_page = 0
                    self.draw_news()
                    self.show_status()
                sw = Switch(parent, flip, P, body, 72)
                sw.set(s["on"])
                sw.grid(row=row, column=5, sticky="e", padx=(4, 0))
                parent.columnconfigure(0, weight=1)
                parent.rowconfigure(row, minsize=30)

            def fill():
                for c in table.winfo_children():
                    c.destroy()
                self.news_status, self.greyed[:] = {}, self.fixed
                for i, group in enumerate(NEWS_GROUPS):
                    col = tk.Frame(table, bg=P.card)
                    col.grid(row=0, column=i, sticky="new", padx=(0, 0 if i == 2 else 32))
                    table.columnconfigure(i, minsize=369 if i == 2 else 405)
                    label(col, group, bold).grid(row=0, column=0, sticky="w", pady=(0, 4))
                    label(col, "Last sync", small, P.muted).grid(
                        row=0, column=2, sticky="w", padx=(8, 0), pady=(0, 4))
                    label(col, "Stories", small, P.muted).grid(
                        row=0, column=3, columnspan=3, sticky="w", padx=(6, 0), pady=(0, 4))
                    for j, s in enumerate(s for s in news.sources if s.get("group") == group):
                        one(col, s, j + 1)
                    if i == 2:              # under the last column, in line with the bins
                        tk.Frame(col, bg=lit("#3a4744"), height=1).grid(
                            row=j + 2, column=0, columnspan=6, sticky="ew", padx=(2, 2))
                        col.rowconfigure(j + 2, minsize=30)
                        end = tk.Frame(col, bg=P.card)
                        end.grid(row=j + 3, column=0, columnspan=6, sticky="ew")
                        col.rowconfigure(j + 3, minsize=30)
                        label(end, "All sites", bold).pack(side="left")
                        every = Round(end, self.purge, body, "Purge all", 72)
                        every.pack(side="right", padx=(4, 0))
                        self.news_count = label(end, "", small, P.muted)
                        self.news_count.pack(side="right")
                        self.greyed.append((every, lambda: not news.stored()))
                mine = sorted((s for s in news.sources if s.get("custom")),
                              key=lambda s: s["name"].lower())
                if mine:
                    top = tk.Frame(table, bg=P.card)
                    top.grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 2))
                    label(top, "My sites", bold).pack(side="left")
                    self.asking = tk.Frame(top, bg=P.card)
                    self.asking.pack(side="left", padx=(12, 0))
                    tk.Frame(top, bg=P.card, height=30).pack(side="left")     # keeps the height
                    ask(None)
                for i, s in enumerate(mine):
                    cell = tk.Frame(table, bg=P.card)
                    cell.grid(row=2 + i // 3, column=i % 3, sticky="ew",
                              padx=(0, 0 if i % 3 == 2 else 32))
                    one(cell, s, 0)
                self.show_status()

            def ask(s):
                """Before a site goes: a question in the line of "My sites"."""
                for c in self.asking.winfo_children():
                    c.destroy()
                if not s:
                    label(self.asking, "X removes the site from this list", small,
                          P.muted).pack(side="left")
                    return
                label(self.asking, "Remove %s?" % self.clip(s["name"], body, 400, 1), body,
                      P.warn).pack(side="left", padx=(0, 10))
                Round(self.asking, lambda: remove(s), body, "Remove", 72).pack(
                    side="left", padx=(0, 4))
                Round(self.asking, lambda: ask(None), body, "Cancel", 72).pack(side="left")

            def remove(s):
                news.sources.remove(s)
                news.forget(s["name"])
                news.save()
                news.save_sync()
                fill()
                self.draw_news()
            self.fixed = []
            self.news_count = None
            self.news_trouble = label(w, "", small, P.warn, anchor="w", justify="left",
                                      wraplength=1050)
            self.news_trouble.pack(fill="x", pady=(4, 0))
            label(w, "Add a site", bold).pack(anchor="w", pady=(4, 0))
            label(w, "Type a name, for example:  liputan6   or a Lemmy community:  lemmy cats",
                  small, P.muted).pack(anchor="w", pady=(0, 4))
            line = tk.Frame(w, bg=P.card)
            line.pack(fill="x", padx=2)
            entry = ttk.Entry(line, width=26, font=body)
            note = label(w, "", small, P.muted, wraplength=1050, justify="left", anchor="w")

            def done(source, problem):
                if not w.winfo_exists():
                    return
                button.configure(state="normal", text="Add")
                note.pack(fill="x", after=line)
                if problem:
                    note.configure(text=problem, fg=P.warn)
                    entry.selection_range(0, "end")   # typing again replaces it
                    return
                old = next((s for s in news.sources if s["name"].lower()
                            == source["name"].lower() or s["site"] == source["site"]
                            and "." in s["site"]), None)
                if old:
                    old["on"] = True
                else:
                    news.sources.append(dict(source, custom=True))
                news.save()
                entry.delete(0, "end")
                note.configure(fg=GREEN[0], text="%s: %s (%s)" % (
                    "Turned on" if old else "Added", (old or source)["name"],
                    (old or source)["site"]))
                fill()

            def add(_=None):
                if str(button["state"]) == "disabled":
                    return
                typed = entry.get()
                button.configure(state="disabled", text="Search")
                note.configure(text="", fg=P.muted)

                def work():
                    source = problem = None
                    try:
                        source = find_source(typed)
                    except Exception as e:  # shown to the user in the window
                        problem = str(e)
                    self.q.put(("call", lambda: done(source, problem)))
                threading.Thread(target=work, daemon=True).start()
            button = ttk.Button(line, text="Add", width=8, style="News.Dark.TButton",
                                command=add)
            button.pack(side="right", padx=(8, 0))
            entry.pack(side="left", fill="both", expand=True)
            entry.bind("<Return>", add)

            choices = tk.Frame(w, bg=P.card)
            choices.pack(fill="x", pady=(12, 0))
            choices.columnconfigure(0, minsize=214)

            def choose(row, title, values, now, chosen, grey=None):
                """One setting: a name, a bar, and room for a note."""
                name = label(choices, title, bold)
                name.grid(row=row, column=0, sticky="w")
                bar = Bar(choices, values, now, chosen, body)
                bar.grid(row=row, column=1, pady=2, sticky="w")
                extra = label(choices, "", small, P.muted)
                extra.grid(row=row, column=2, sticky="w", padx=(12, 0))
                if grey:
                    self.fixed.append((bar, grey))
                    self.fixed.append((name, grey))
                return extra

            def hint(row, rows, text):
                lab = label(choices, text, small, P.muted, justify="left", wraplength=356)
                lab.grid(row=row, column=3, rowspan=rows, sticky="w")
                hints.append(lab)

            def speed(n):
                news.seconds = self.news_left = n
                news.save(look=False)

            def layout(v):
                news.layout = v
                news.save(look=False)
                self.draw_news()

            def again():
                """The choice of stories has changed."""
                news.save(look=False)
                self.trail, self.news_page = [], 0
                self.draw_news()
                self.show_status()

            def videos(v):
                news.no_video = v
                again()

            def reading(v):
                if v == "delete":           # also those that were hidden until now
                    for h in news.stored():
                        if news.was_read(code(h["link"])):
                            news.drop(code(h["link"]))
                    news.save_read()
                    news.wake.set()
                news.read_do = v
                again()

            def when(v):
                news.read_when = v
                again()
            idle = lambda: not news.active()        # without sites the news settings do nothing
            choose(0, "Look for news every", [(n, "%d min" % n) for n in MINUTES],
                   news.minutes, news.change_minutes, idle)
            choose(1, "Show each story for", [(n, "%d sec" % n) for n in SECONDS],
                   news.seconds, speed, idle)
            choose(2, "Photo layout", [(v, v.capitalize()) for v in LAYOUTS],
                   news.layout, layout, lambda: idle() or not Image)
            hint(1, 2, "Whole cuts nothing. Fill cuts the edges to fill the box. "
                 "Auto fills only with large photos that lose little.")
            self.news_hidden = choose(4, "Hide video stories", [(False, "Off"), (True, "On")],
                                      news.no_video, videos, idle)
            self.news_read = choose(5, "Read stories", [(v, v.capitalize()) for v in READ_DO],
                                    news.read_do, reading, idle)
            choose(6, "Read means", [(v, v.capitalize()) for v in READ_WHEN], news.read_when,
                   when, lambda: idle() or news.read_do == "keep")
            hint(4, 3, "Hide: they come back with Keep. Delete: gone for good.\n"
                 "Opened: you clicked the story. Shown: it was in the news box once.\n"
                 "Bin: removes the stories you have now.")
            tk.Frame(choices, bg=lit("#3a4744"), height=1).grid(
                row=8, column=0, columnspan=4, sticky="ew", pady=(4, 10), padx=2)

            def night(v):
                self.night = v
                self.save_window()
                self.root.after(550, self.look_at_clock)    # after the bounce

            def limit(v):
                self.pump_limit = v
                self.save_window()
                self.watch_motors()
            choose(9, "Night mode", [(v, v.capitalize() if v in ("off", "always")
                                      else v + " - 06") for v in NIGHTS], self.night, night)
            choose(10, "Pump warning", [(n, "Off" if not n else "%d min" % n if n < 120 else
                                         "2 hours") for n in PUMP_LIMITS], self.pump_limit,
                   limit, lambda: bool(self.devices) and all(
                       d.motor() is None for d in self.devices.values()))
            hint(9, 2, "Night mode: darker colours between these hours.\n"
                 "Pump warning: the card turns orange after this time.")
            choices.columnconfigure(2, minsize=135)
            choices.columnconfigure(3, weight=1)
            label(choices, "%s %d, %s" % (LABEL + " build" if LABEL else "Build", VERSION,
                                          BUILT), small, P.muted).grid(
                row=0, column=3, sticky="nw", pady=(8, 0))
            tk.Frame(w, bg=P.card, height=10).pack()
            fill()
            w.update_idletasks()
            sw, sh, x, y, aw, ah = self.desk.area()
            for lab in hints:               # many own sites: the help text makes room
                if w.winfo_reqheight() + 30 > ah:
                    lab.grid_remove()
                    w.update_idletasks()
            rx, ww = self.root.winfo_rootx(), w.winfo_reqwidth()
            left = rx - ww - 30 if self.snapped else x + (aw - ww) // 2
            w.geometry("+%d+%d" % (place or (max(0, left), y + max(0, (
                ah - w.winfo_reqheight() - 30) // 2))))
            entry.focus_set()

        def show_status(self):
            """Numbers and grey parts in the Settings window."""
            if not (self.news_win and self.news_win.winfo_exists()):
                return
            bad, total = [], 0
            for name, (label, s, count, sync) in self.news_status.items():
                why = self.news.status.get(name) if s["on"] else None
                label.configure(fg=Black.warn if why else Black.ink if s["on"] else GREY[1])
                sync.configure(text=sync_time(self.news.synced.get(name)),
                               fg=Black.muted if s["on"] else GREY[1])
                n = len(self.news.stored([name])) if s["on"] else ""
                count.configure(text=n)
                total += n or 0
                if why:
                    bad.append("%s (%s)" % (name, why))
            self.news_trouble.configure(
                text="Not working now: " + ", ".join(bad) if bad else "")
            only, self.news_only = self.news_only, None     # count over all of the sites
            video, read = len(self.stories("video")), len(self.stories("read"))
            self.news_only = only
            self.news_hidden.configure(
                text="%d hidden now" % video if self.news.no_video else "")
            self.news_read.configure(
                text="%d hidden now" % read if self.news.read_do == "hide" else "")
            if self.news_count and self.news_count.winfo_exists():
                self.news_count.configure(text="%d stor%s" % (total, "y" if total == 1 else "ies"))
            for part, grey in self.greyed:
                if isinstance(part, tk.Label):
                    part.configure(fg=GREY[1] if grey() else Black.ink)
                else:
                    part.set_grey(grey())

        # ---- window settings
        def size(self):
            return self.root.winfo_width(), self.root.winfo_height()

        def chosen(self):
            return self.custom if self.mode == "custom" and self.custom else SIZE

        def show_settings(self):
            """Default and Custom are on while the window has exactly that size."""
            now, free = self.size(), not self.snapped
            is_default = free and now == SIZE
            is_custom = free and not is_default and now == self.custom
            # Custom has no effect without a saved size, or a new one to save.
            grey = () if self.custom or free and not is_default else ("Custom",)
            self.face.set({"Default": is_default, "Custom": is_custom,
                           "Always top": self.on_top, "Snap": self.snapped}, grey)

        def window_changed(self, e):
            if e.widget is self.root:
                self.show_settings()

        def save_window(self):
            try:
                save_json(WINDOW, {"on_top": self.on_top, "snap": self.snapped,
                                   "mode": self.mode, "custom": self.custom,
                                   "night": self.night, "pump": self.pump_limit})
            except OSError:
                pass

        def toggle_top(self):
            self.on_top = not self.on_top
            self.root.attributes("-topmost", self.on_top)
            self.reserve()
            self.show_settings()
            self.save_window()

        def reserve(self):
            """Other windows make room only while both Snap and On top are on."""
            if self.snapped and self.on_top and self.strip:
                self.desk.reserve(*self.strip)
            else:
                self.desk.reserve(0)

        def toggle_default(self):
            """On: normal size. Off: back to the custom size, if one is saved."""
            at_default = not self.snapped and self.size() == SIZE
            self.use("custom" if at_default and self.custom else "default")

        def toggle_custom(self):
            """On: save this size, or return to the saved one. Off: normal size."""
            now = self.size()
            if not self.custom and (self.snapped or now == SIZE):
                self.say("Drag the window to the size you like first, "
                         "then press Custom to save it.", 5000)
            elif self.snapped:
                self.use("custom")
            elif now == self.custom:
                self.use("default")
            else:
                if now != SIZE:
                    self.custom = now
                self.use("custom")

        def use(self, mode):
            self.mode = mode
            if self.snapped:            # choosing a size ends Snap
                self.toggle_snap()
                return
            self.save_window()
            self.resize()
            self.show_settings()

        def resize(self):
            if self.desk.maximized():       # possible with some other desktops
                self.desk.restore()
            self.root.geometry("%dx%d" % self.chosen())

        def toggle_snap(self):
            self.snapped = not self.snapped
            self.save_window()
            if self.snapped:
                if self.desk.maximized():
                    self.desk.restore()
                self.root.minsize(1, 1)
                self.bar.pack_forget()
                self.snap()
                return
            self.placed = self.strip = None
            self.news_box.place_forget()
            self.reserve()
            self.root.resizable(True, True)
            self.root.minsize(*SMALLEST)
            self.scale(1)
            self.banner.configure(wraplength=0)
            self.header()
            self.rebuild()
            self.canvas.itemconfigure(self.win, height=0)
            w, h, x, y, aw, ah = self.desk.area()
            cw, ch = self.chosen()
            self.root.geometry("%dx%d+%d+%d" % (
                cw, ch, x + max(0, (aw - cw) // 2), y + max(0, (ah - ch) // 4)))
            self.show_settings()

        def snap(self):
            """Free our old strip first, so the free area is measured without it."""
            self.placed = self.strip = None
            self.reserve()
            self.root.after(250, self.place)

        def place(self):
            if not self.snapped:
                return
            sw, sh, x, y, w, h = self.desk.area()
            l, r, t, b = self.desk.frame()
            total = SNAP_WIDTH + l + r
            self.most = h - t - b
            self.root.resizable(True, True)
            self.root.geometry("%dx%d+%d+%d" % (SNAP_WIDTH, self.most, x + w - total, y))
            self.banner.configure(wraplength=SNAP_WIDTH - 40)
            self.fit()
            self.placed = (sw, sh, y, h)
            self.strip = (sw - (x + w) + total, y, y + h - 1)
            self.root.after(300, self.reserve)

        def fit(self):
            """Largest text at which every card is visible without scrolling."""
            self.fitting = None
            if not self.snapped or not self.most:
                return
            high, wide = self.most, SNAP_WIDTH
            for k in (0.76, 0.72, 0.68, 0.6, 0.52, 0.45):
                self.scale(k)
                self.header()
                self.render()
                self.root.update_idletasks()
                room = high - self.top.winfo_reqheight()
                if self.banner.winfo_manager():
                    room -= self.banner.winfo_reqheight()
                need = self.grid.winfo_reqheight()
                if need <= room and self.grid.winfo_reqwidth() <= wide - 2:
                    break
            used = high - room + need + 5
            if high - used - 6 >= 110:
                gap = 1 + max(2, round(4 * k))      # in line with the cards
                self.place_news(gap, used, wide - 2 * gap, high - used - 6, 1, 0, 3)
            else:
                self.news_box.place_forget()
            self.root.resizable(True, True)
            self.root.geometry("%dx%d" % (wide, high))
            self.root.resizable(False, False)
            self.canvas.itemconfigure(self.win, height=need, width=wide - 2)
            self.canvas.coords(self.win, 1, 0)
            self.canvas.yview_moveto(0)
            self.tick_clocks()

        def refit(self):
            if self.snapped and self.placed and not self.fitting:
                self.fitting = self.root.after(100, self.fit)

        def wheel(self, e, d):
            w = e.widget
            while w is not None and not isinstance(w, str):
                if w is self.news_box:
                    self.turn_page(d)
                    return
                target = getattr(w, "scroll_target", None)
                if target or w is self.root:
                    c = target or self.canvas
                    if c.bbox("all") and c.bbox("all")[3] > c.winfo_height():
                        c.yview_scroll(d * 2, "units")
                    return
                w = w.master

        def scrolled(self, first, last):
            """Show the scroll bar only while some cards are out of sight."""
            self.bar.set(first, last)
            need = not self.snapped and (float(first) > 0 or float(last) < 1)
            if need and not self.bar.winfo_manager():
                self.bar.pack(side="right", fill="y", before=self.canvas)
            elif not need and self.bar.winfo_manager():
                self.bar.pack_forget()

        def resized(self, e):
            if not self.snapped:
                self.canvas.coords(self.win, 12, 0)
                self.canvas.itemconfigure(self.win, width=e.width - 24)
                self.plan_news()

        def arrange(self):
            cols = 1 if self.snapped else COLS
            for c in range(COLS):
                self.grid.columnconfigure(c, weight=1 if c < cols else 0,
                                          uniform="c" if c < cols else "")
            gap = max(2, round(4 * self.k)) if self.snapped else 8
            names = [n for n in self.order() if n in self.views]
            for r in range(max(len(names), self.grid.grid_size()[1]) + 1):
                self.grid.rowconfigure(r, weight=1 if self.snapped and r < len(names) else 0)
            for i, name in enumerate(names):
                self.views[name]["card"].grid(row=i // cols, column=i % cols,
                                              sticky="nsew", padx=gap, pady=gap)

        def order(self):
            """ORDER first, then other switches, sensors, remotes, repeaters."""
            first = [same(n) for n in ORDER]

            def rank(d):
                sets = any(f["access"] & 2 and f["parent"] for f in d.features)
                name = same(d.name)
                return (first.index(name) if name in first else len(first),
                        0 if sets else 2 if d.type == "Router" else 1, name)
            return [d.name for d in sorted(self.devices.values(), key=rank)]

        # ---- cards
        def rebuild(self):
            if self.snapped:
                self.fit()
            else:
                self.render()

        def render(self):
            for v in self.views.values():
                v["card"].destroy()
            self.views, self.clocks = {}, {}
            self.empty.grid_remove()
            shown = [d for d in self.devices.values() if d.useful()]
            if not shown:
                self.empty.configure(text="No Zigbee devices are paired yet.")
                self.empty.grid(row=0, column=0, columnspan=12)
            for d in shown:
                self.views[d.name] = self.make_card(d)
            self.arrange()
            for d in self.devices.values():
                self.refresh(d)

        def make_card(self, d):
            if self.snapped:
                return self.make_small_card(d)
            P = self.pal = self.palette(d)
            card = tk.Frame(self.grid, bg=P.card, highlightthickness=1,
                            highlightbackground=P.line, padx=16, pady=12)
            head = tk.Frame(card, bg=P.card)
            head.pack(fill="x")
            tk.Label(head, text=d.title, bg=P.card, fg=P.ink, font=self.f["h"],
                     anchor="w").pack(side="left")
            icon = tk.Label(head, bg=P.card, bd=0)
            status = tk.Label(card, bg=P.card, fg=P.muted, font=self.f["s"], anchor="w")
            status.pack(fill="x", pady=(0, 6))
            body = tk.Frame(card, bg=P.card)
            body.pack(fill="both", expand=True)
            main, reads = self.shown(d)
            rows = []
            for f in main:
                rows.append(self.control(body, d, f))
                if f["property"] in d.timed():
                    self.timer(body, d, f)
            if d.motor() is not None:
                icon.pack(side="right")
                self.motor_rows(body, d, icon)
            if any(f["property"] == "action" for f in d.features):
                rows.append(self.reading(body, d, {
                    "property": "action", "type": "text", "label": "Last button"}))
            rows += [self.reading(body, d, f) for f in reads]
            if not rows:
                tk.Label(body, text=d.description, bg=P.card, fg=P.muted, anchor="w",
                         justify="left", wraplength=280).pack(fill="x", pady=4)
            foot = tk.Frame(card, bg=P.card)
            foot.pack(fill="x", pady=(8, 0))
            info = tk.Label(foot, bg=P.card, fg=P.muted, font=self.f["s"], anchor="w")
            info.pack(side="left")
            ttk.Button(foot, text="Details", width=8, style=P.button,
                       command=lambda: self.open_detail(d.name)).pack(side="right", padx=(0, 2))
            return {"pal": P, "card": card, "status": status, "info": info, "rows": rows}

        def shown(self, d):
            """The controls and the readings that belong on a card."""
            normal = [f for f in d.features if f.get("category") is None]
            main = [f for f in normal if f["parent"] and f["access"] & 2
                    and (f["type"] in ("binary", "color") or f["name"] in
                         ("state", "brightness", "color_temp", "position",
                          "occupied_heating_setpoint", "current_heating_setpoint"))]
            reads = [f for f in normal if f not in main and f["access"] & 1
                     and not f["access"] & 2 and f["property"] not in SKIP
                     and f["type"] in ("binary", "numeric", "enum", "text")][:6]
            return main, reads

        def make_small_card(self, d):
            """Card for the snapped panel: switches share a line to save height."""
            P, k = self.palette(d), self.k
            self.pal = P
            card = tk.Frame(self.grid, bg=P.card, highlightthickness=1,
                            highlightbackground=P.line, padx=round(6 * k),
                            pady=round(2 * k))
            st = ttk.Style()
            small = "Small." + P.button
            st.configure(small, font=self.f["s"], padding=(round(5 * k), 0))
            head = tk.Frame(card, bg=P.card)
            head.pack(fill="x")
            ttk.Button(head, text="Details", width=7, style=small,
                       command=lambda: self.open_detail(d.name)).pack(side="right", padx=(0, 2))
            tk.Label(head, text=d.title, bg=P.card, fg=P.ink, font=self.f["h"], pady=0,
                     anchor="w").pack(side="left", fill="x")
            icon = tk.Label(head, bg=P.card, bd=0)
            foot = tk.Frame(card, bg=P.card)
            foot.pack(side="bottom", fill="x")
            body = tk.Frame(card, bg=P.card)
            body.pack(fill="x", expand=True)

            main, reads = self.shown(d)
            gangs = [f for f in main if f["type"] == "binary"]
            rows = []
            for i in range(0, len(gangs), 2):
                line = tk.Frame(body, bg=P.card)
                line.pack(fill="x")
                for side, f in zip(("left", "right"), gangs[i:i + 2]):
                    cell = tk.Frame(line, bg=P.card)
                    alone = len(gangs[i:i + 2]) == 1
                    cell.pack(side=side, fill="x" if alone else "none", expand=alone)
                    rows.append(self.control(cell, d, f))
            rows += [self.control(body, d, f) for f in main if f not in gangs]
            if d.motor() is not None:
                icon.pack(side="left", padx=(6, 0))
                self.motor_rows(body, d, icon)
            if any(f["property"] == "action" for f in d.features):
                reads = [{"property": "action", "type": "text",
                          "label": "Last button"}] + reads
            if reads:
                rows.append(self.short_readings(body, d, reads))

            timed = [f for f in main if f["property"] in d.timed()]
            info = tk.Label(foot, bg=P.card, fg=P.muted, font=self.f["s"], pady=0)
            if timed:
                for f in timed:
                    self.timer(foot, d, f, small=True)
            else:
                info.pack(side="right")
            status = tk.Label(foot, bg=P.card, fg=P.muted, font=self.f["s"], pady=0,
                              anchor="w")
            status.pack(side="left")
            foot.status = status
            return {"pal": P, "card": card, "status": status, "info": info, "rows": rows}

        def short_readings(self, parent, d, feats):
            P = self.pal
            box = tk.Frame(parent, bg=P.card)
            box.pack(fill="x")
            box.columnconfigure(0, weight=1)
            labs = []
            for i, f in enumerate(feats):
                lab = tk.Label(box, bg=P.card, font=self.f["s"], anchor="w", pady=0)
                lab.grid(row=i // 2, column=i % 2, sticky="e" if i % 2 else "w")
                labs.append((f, lab))

            def update():
                for f, lab in labs:
                    v = d.state.get(f["property"])
                    alarm = f["property"] in ALARMS and v is True
                    lab.configure(text="%s %s" % (label_of(f), show(f, v)),
                                  fg=P.warn if alarm else P.ink)
            return update

        def palette(self, d):
            """Orange: its motor runs too long. White: a timed switch is on."""
            if self.too_long(d):
                return Orange
            lit = any(d.state.get(f["property"]) == f.get("value_on", True)
                      for f in d.features if f["property"] in d.timed())
            return White if lit else Black

        def usable(self, d=None):
            """Can commands be sent now? For a device: does it answer, too?"""
            return (self.connected and self.bridge != "offline"
                    and (d is None or d.online is not False))

        def refresh_all(self):
            for d in list(self.devices.values()):
                self.refresh(d)

        def refresh(self, d):
            v = self.views.get(d.name)
            if not v:
                return
            if v["pal"] is not self.palette(d):
                place = v["card"].grid_info()
                v["card"].destroy()
                self.clocks.pop(d.name, None)
                v = self.views[d.name] = self.make_card(d)
                if place:
                    v["card"].grid(**place)
                self.tick_clocks()
            P = v["pal"]
            text, bad = d.status()
            v["status"].configure(text=text, fg=P.warn if bad else P.muted)
            edge = P.warn if bad else P.line
            v["card"].configure(highlightbackground=edge, highlightcolor=edge)
            info = []
            if isinstance(d.state.get("battery"), (int, float)):
                info.append("Battery %d%%" % d.state["battery"])
            if isinstance(d.state.get("linkquality"), (int, float)):
                info.append("Signal %d" % d.state["linkquality"])
            v["info"].configure(text="   ".join(info))
            for update in v["rows"]:
                update()
            if self.detail and self.detail["name"] == d.name:
                self.detail["status"].configure(
                    text=text, fg=Black.warn if bad else Black.muted)
                for update in self.detail["rows"]:
                    update()

        def timer(self, parent, d, f, small=False):
            P = self.pal
            lab = tk.Label(parent, bg=P.card, fg=P.ink, font=self.f["b"], anchor="e")
            if small:
                lab.configure(pady=0)
                lab.pack(side="right")
            else:
                lab.pack(fill="x")
                old = tk.Label(parent, bg=P.card, fg=P.muted, font=self.f["s"], anchor="e")
                old.pack(fill="x", pady=(0, 4))

            def update():
                rec = self.since.get((d.name, f["property"]))
                if not rec:
                    lab.configure(text="")
                    return
                value, start, exact, before = rec
                on = value == f.get("value_on", True)
                lab.configure(fg=P.on if on else P.ink, text="%s for %s%s" % (
                    "ON" if on else "OFF", "" if exact else "at least ",
                    clock(time.time() - start)))
                if not small:
                    old.configure(text="" if before is None else "Before that: %s for %s" % (
                        "OFF" if on else "ON", before))
                elif parent.winfo_width() > 1:
                    # One line for two things: if only one fits, a warning comes first.
                    status, both = parent.status, (lab.winfo_reqwidth()
                                                   + parent.status.winfo_reqwidth())
                    fits, bad = both <= parent.winfo_width(), d.status()[1]
                    for w, side, wanted in ((lab, "right", fits or not bad),
                                            (status, "left", fits or bad)):
                        if wanted and not w.winfo_manager():
                            w.pack(side=side)
                        elif not wanted and w.winfo_manager():
                            w.pack_forget()
            self.clocks.setdefault(d.name, []).append(update)

        def tick_clocks(self):
            for updates in self.clocks.values():
                for update in updates:
                    update()

        def note_changes(self, d, saved):
            """A saved status has no time, so its timer is only a minimum."""
            for p in d.timed():
                v, rec = d.state.get(p), self.since.get((d.name, p))
                if v is None or rec and rec[0] == v:
                    continue
                now, before = time.time(), None
                if rec and not saved:
                    before = ("" if rec[2] else "at least ") + clock(now - rec[1])
                self.since[(d.name, p)] = [v, now, bool(rec) and not saved, before]
            self.tick_clocks()

        # ---- motors: running time, measured by their current
        def load_motors(self):
            """Today's times. `was`: it ran when they were saved, at time `seen`."""
            blank = {"day": "", "total": 0, "runs": 0, "last": 0, "was": False, "seen": 0}
            try:
                with open(MOTOR_LOG) as f:
                    saved = json.load(f)
                out = {}
                for name, m in saved.items():
                    out[name] = {k: type(v)(m.get(k, v)) for k, v in blank.items()}
                    out[name].update(on=None, since=0, exact=False)
                return out
            except (OSError, ValueError, TypeError, AttributeError):
                return {}

        def save_motors(self):
            self.motor_saved = now = time.time()
            try:
                save_json(MOTOR_LOG, {name: {
                    "day": m["day"], "total": round(m["total"]), "runs": m["runs"],
                    "last": round(m["last"]), "was": bool(m["on"]), "seen": round(now)}
                    for name, m in self.motors.items()})
            except OSError:
                pass

        def note_motor(self, d, saved):
            """Look whether the motor has started or stopped."""
            if d.motor() is None:
                return
            now, on = time.time(), d.running()
            m = self.motors.setdefault(d.name, {
                "day": "", "total": 0, "runs": 0, "last": 0, "was": False, "seen": 0,
                "on": None, "since": now, "exact": False})
            if on == m["on"]:
                return
            self.new_day(m)
            if m["on"]:
                m["last"] = now - m["since"]
            # The panel was closed for a moment while the motor ran: the same run.
            if on and not (m["on"] is None and m["was"] and now - m["seen"] < 900):
                m["runs"] += 1
            m.update(exact=m["on"] is not None and not saved, on=on, since=now, tick=now,
                     was=False)
            self.save_motors()
            self.tick_clocks()

        def new_day(self, m):
            today = time.strftime("%Y-%m-%d")
            if m["day"] != today:
                m.update(day=today, total=0, runs=1 if m["on"] else 0)

        def count_motors(self):
            """Every second: add to today's running time. A new day starts at 0."""
            now, busy = time.time(), False
            for m in self.motors.values():
                self.new_day(m)
                if m["on"]:
                    m["total"] += max(0, min(5, now - m["tick"]))
                    m["tick"], busy = now, True
            if busy and now - self.motor_saved > 300:
                self.save_motors()

        def too_long(self, d):
            m = self.motors.get(d.name)
            return bool(self.pump_limit and d.motor() is not None and m and m["on"]
                        and time.time() - m["since"] > self.pump_limit * 60)

        def watch_motors(self):
            """Every second: does a card have to turn orange, or black again?"""
            for d in self.devices.values():
                v = self.views.get(d.name)
                if v and d.motor() is not None and v["pal"] is not self.palette(d):
                    self.refresh(d)

        def motor_rows(self, parent, d, icon):
            """The two times on a motor's card; the icon turns green while it runs."""
            P, small = self.pal, self.snapped
            box = tk.Frame(parent, bg=P.card)
            box.pack(fill="x", pady=0 if small else (4, 0))
            now = tk.Label(box, bg=P.card, font=self.f["b"], pady=0, bd=0)
            day = tk.Label(box, bg=P.card, fg=P.muted, font=self.f["s"], pady=0, bd=0)
            if small:
                now.pack(side="left")
                day.pack(side="right")
            else:
                now.pack(anchor="e")
                day.pack(anchor="e")

            def update():
                m = self.motors.get(d.name)
                on = m and m["on"]
                icon.configure(image=self.motor_icon("on" if on else "off",
                                                     P.ink if P is Orange else None))
                if not m or on is None:
                    now.configure(text="Motor: no signal", fg=P.muted)
                else:
                    now.configure(fg=P.on if on else P.ink, text="%s %s%s" % (
                        "Running" if on else "Stopped", "" if m["exact"] or small
                        else "at least ", clock(time.time() - m["since"])))
                if not m:
                    return
                text = "Today " + clock(m["total"])
                if P is Orange:
                    text = "too long" if small else (
                        "Longer than %d min. Check the pump." % self.pump_limit)
                elif not small:
                    text += ", %d run%s" % (m["runs"], "" if m["runs"] == 1 else "s")
                    if m["last"]:
                        text += "   Last run " + clock(m["last"])
                day.configure(text=text)
            self.clocks.setdefault(d.name, []).append(update)
            update()

        # ---- one row per feature; each returns a function that redraws it
        def row(self, parent, f):
            P = self.pal
            r = tk.Frame(parent, bg=P.card)
            r.pack(fill="x", pady=round(3 * self.k))
            tk.Label(r, text=label_of(f), bg=P.card, fg=P.ink, font=self.f["n"],
                     pady=0, anchor="w").pack(side="left")
            return r

        def reading(self, parent, d, f):
            P = self.pal
            r = self.row(parent, f)
            val = tk.Label(r, bg=P.card, fg=P.ink, font=self.f["b"], anchor="e",
                           justify="right", wraplength=260)
            val.pack(side="right")

            def update():
                v = d.state.get(f["property"])
                alarm = f["property"] in ALARMS and v is True
                val.configure(text=show(f, v), fg=P.warn if alarm else P.ink)
            return update

        def control(self, parent, d, f):
            P = self.pal
            t, p = f["type"], f["property"]
            key = (d.name, p)
            r = self.row(parent, f)
            send = lambda v: self.send(d, p, v)

            def current():
                if key in self.pending:
                    return self.pending[key][0], True
                return d.state.get(p), False

            if t == "binary":
                on, off = f.get("value_on", True), f.get("value_off", False)
                sw = Switch(r, lambda want: send(on if want else off), P,
                            self.f["w"])
                sw.pack(side="right", padx=(8, 0))

                def update():
                    v, wait = current()
                    # Grey, but an offline device may still be tried.
                    sw.set(None if v is None else v == on, wait, not self.usable(d))
                return update

            if t == "enum":
                values = f.get("values") or []
                if len(values) <= 3 or not f["access"] & 1:
                    box = tk.Frame(r, bg=P.card)
                    box.pack(side="right")
                    btns = []
                    for i, v in enumerate(values):
                        b = ttk.Button(box, text=str(v).replace("_", " ").capitalize(),
                                       style=P.button,
                                       command=lambda v=v: send(v))
                        b.grid(row=i // 3, column=i % 3, padx=2, pady=2)
                        btns.append((v, b))

                    def update():
                        v, _ = current()
                        for val, b in btns:
                            b.configure(state="normal" if self.usable() else "disabled", style="Go.TButton" if v is not None and v == val
                                        else P.button)
                    return update
                cb = ttk.Combobox(r, state="readonly", width=16,
                                  values=[str(v) for v in values])
                cb.pack(side="right")
                cb.bind("<<ComboboxSelected>>", lambda e: send(values[cb.current()]))
                for ev in ("<Button-4>", "<Button-5>"):
                    cb.bind(ev, lambda e: "break")  # scrolling must not change it

                def update():
                    v, _ = current()
                    cb.configure(state="readonly" if self.usable() else "disabled")
                    cb.set("" if v is None else str(v))
                return update

            if t == "numeric" and "value_min" in f and "value_max" in f:
                lo, hi = f["value_min"], f["value_max"]
                step = f.get("value_step") or 1
                num = tk.Label(r, bg=P.card, fg=P.ink, font=self.f["b"], width=9, anchor="e")
                num.pack(side="right")
                held = [False]

                def snap(x):
                    x = round((float(x) - lo) / step) * step + lo
                    x = min(hi, max(lo, x))
                    return int(x) if float(x).is_integer() else round(x, 3)

                def text(x):
                    if p == "brightness" and hi > 100:
                        return "%d%%" % round(x * 100 / hi)
                    return show(f, x)

                sc = ttk.Scale(r, from_=lo, to=hi, length=130, command=lambda x:
                               num.configure(text=text(snap(x))) if held[0] else None)
                sc.pack(side="right", fill="x", expand=True, padx=(10, 0))

                def down(_):
                    held[0] = self.usable()

                def up(_):
                    if held[0]:
                        held[0] = False
                        if self.usable():
                            send(snap(sc.get()))
                sc.bind("<ButtonPress-1>", down)
                sc.bind("<ButtonRelease-1>", up)

                def update():
                    if held[0]:
                        return
                    v, _ = current()
                    sc.state(["!disabled" if self.usable() else "disabled"])
                    if isinstance(v, (int, float)):
                        sc.set(v)
                        num.configure(text=text(v))
                    else:
                        num.configure(text="-")
                return update

            if t == "color":
                def pick():
                    c = colorchooser.askcolor(parent=self.root, title=d.title)[1]
                    if c:
                        self.send(d, "color", {"hex": c}, track=False)
                b = ttk.Button(r, text="Choose...", style=P.button, command=pick)
                b.pack(side="right")
                return lambda: b.configure(state="normal" if self.usable() else "disabled")

            if t in ("numeric", "text"):
                var = tk.StringVar()
                ent = ttk.Entry(r, textvariable=var, width=14)

                def go(_=None):
                    v = var.get().strip()
                    if t == "numeric":
                        try:
                            v = float(v)
                            v = int(v) if v.is_integer() else v
                        except (ValueError, OverflowError):
                            self.root.bell()
                            return
                    send(v)
                put = ttk.Button(r, text="Set", style=P.button, command=go)
                put.pack(side="right")
                ent.pack(side="right", padx=6)
                ent.bind("<Return>", go)

                def update():
                    for x in (put, ent):
                        x.configure(state="normal" if self.usable() else "disabled")
                    if self.root.focus_get() is not ent:
                        v, _ = current()
                        var.set("" if v is None else str(v))
                return update
            r.destroy()
            return self.reading(parent, d, f)

        # ---- details window
        def open_detail(self, name):
            if self.detail:
                self.detail["win"].destroy()
                self.detail = None
            d = self.devices.get(name)
            if not d:
                return
            P = self.pal = Black
            cards = self.k
            self.scale(1)   # this window keeps normal text while the panel is snapped
            w = tk.Toplevel(self.root, bg=P.card)
            w.title(d.title)
            w.geometry("560x640")
            w.transient(self.root)

            def close(_=None):
                self.detail = None
                w.destroy()
            w.protocol("WM_DELETE_WINDOW", close)
            w.bind("<Escape>", close)
            c = tk.Canvas(w, bg=P.card, highlightthickness=0)
            bar = ttk.Scrollbar(w, command=c.yview)
            c.pack(side="left", fill="both", expand=True)

            def scrolled(first, last):
                """The scroll bar shows only when there is something to scroll."""
                bar.set(first, last)
                need = float(first) > 0 or float(last) < 1
                if need and not bar.winfo_manager():
                    bar.pack(side="right", fill="y", before=c)
                elif not need and bar.winfo_manager():
                    bar.pack_forget()
            c.configure(yscrollcommand=scrolled)
            w.scroll_target = c
            box = tk.Frame(c, bg=P.card, padx=22, pady=18)
            win = c.create_window(0, 0, window=box, anchor="nw")
            box.bind("<Configure>", lambda e: c.configure(scrollregion=c.bbox("all")))
            c.bind("<Configure>", lambda e: c.itemconfigure(win, width=e.width))
            tk.Label(box, text=d.title, bg=P.card, fg=P.ink, font=self.f["t"],
                     anchor="w").pack(fill="x")
            for t in (d.description, d.model):
                if t:
                    tk.Label(box, text=t, bg=P.card, fg=P.muted, anchor="w",
                             justify="left", wraplength=480).pack(fill="x")
            status = tk.Label(box, bg=P.card, fg=P.muted, anchor="w")
            status.pack(fill="x")
            rows = []
            can = [f for f in d.features if f["access"] & 2]
            for title, feats in (
                    ("Control", [f for f in can if f.get("category") != "config"]),
                    ("Readings", [f for f in d.features if not f["access"] & 2]),
                    ("Device settings", [f for f in can if f.get("category") == "config"])):
                if not feats:
                    continue
                tk.Label(box, text=title, bg=P.card, fg=P.ink, font=self.f["h"],
                         anchor="w").pack(fill="x", pady=(16, 4))
                for f in feats:
                    make = self.control if f["access"] & 2 else self.reading
                    rows.append(make(box, d, f))
            self.detail = {"win": w, "name": name, "status": status, "rows": rows}
            self.scale(cards)
            self.refresh(d)

        # ---- sending
        def send(self, d, prop, value, track=True):
            try:
                if not self.connected:
                    raise OSError
                self.broker.publish("%s/%s/set" % (self.conf["base"], d.name),
                                    {prop: value})
            except (OSError, AttributeError):
                self.say("Not connected, so nothing was sent.", 5000)
                self.refresh(d)
                return
            readable = any(f["property"] == prop and f["access"] & 1 for f in d.features)
            if track and readable:
                token = object()
                self.pending[(d.name, prop)] = (value, token)
                self.root.after(6000, lambda: self.expire(d.name, prop, token))
            self.refresh(d)

        def expire(self, name, prop, token):
            if self.pending.get((name, prop), (0, 0))[1] is token:
                del self.pending[(name, prop)]
                d = self.devices.get(name)
                if d:
                    d.problem = "No reply to the last command"
                    self.refresh(d)

        # ---- messages from the network
        def pump(self, *_):
            """Handle what the network, news and photo threads have sent."""
            self.q.heard()
            for _ in range(300):
                try:
                    kind, data = self.q.get_nowait()
                except queue.Empty:
                    return
                try:
                    self.handle(kind, data)
                except Exception:       # one bad message must not stop the panel
                    traceback.print_exc()
            self.root.after(1, self.pump)       # more is waiting: let the window draw first

        def handle(self, kind, data):
            if kind == "msg":
                self.message(*data)
            elif kind == "up":
                self.connected = True
                self.say(None)
                self.refresh_all()
                self.root.after(6000, self.check_data)
            elif kind == "down":
                self.connected = False
                self.say(data + "  Trying again...")
                self.refresh_all()
            elif kind == "login":
                self.connected = False
                self.login("Please log in again. The Pi no longer accepts "
                           "this computer's saved login.")
            elif kind == "photo":
                self.photo_ready(data)
            elif kind == "news":
                for h in data:
                    h["id"] = code(h["link"])
                had = {h["link"] for h in self.news_items}
                if self.paused:
                    data = around(data, [t.item["link"] for t in self.tiles if t.item])
                elif any(h["new"] and h["link"] not in had for h in data) or not had:
                    self.news_page = 0          # show what has just come in
                    self.news_left = self.news.seconds
                self.news_items = data
                if self.paused:
                    now = self.tiles[0].item if self.tiles else None
                    self.news_page = next((i for i, h in enumerate(self.stories())
                                           if now and h["link"] == now["link"]), 0)
                self.photos.retry()
                self.draw_news()
                self.show_status()
            elif kind == "call":
                data()

        def check_data(self):
            if self.connected and self.sig is None:
                self.empty.configure(text="Connected to Mosquitto, but Zigbee2MQTT "
                                          "has not sent its device list.")

        def message(self, topic, raw, saved):
            rest = topic[len(self.conf["base"]) + 1:]
            try:
                data = json.loads(raw)
            except ValueError:
                data = raw.decode("utf-8", "replace")
            if rest == "bridge/devices" and isinstance(data, list):
                self.device_list(data, raw)
            elif rest == "bridge/state":
                self.bridge = data.get("state") if isinstance(data, dict) else data
                self.say(None)
                self.refresh_all()
            elif rest == "bridge/logging" and isinstance(data, dict):
                m = re.search(r"to '([^']+)' failed", str(data.get("message", "")))
                d = m and self.devices.get(m.group(1))
                if d and data.get("level") == "error" and not saved:
                    d.problem = "Not responding"
                    for k in [k for k in self.pending if k[0] == d.name]:
                        del self.pending[k]
                    self.refresh(d)
            elif not rest.startswith("bridge/"):
                name, avail = rest, False
                if rest.endswith("/availability") and rest not in self.devices:
                    name, avail = rest[:-13], True
                d = self.devices.get(name)
                if d:
                    self.apply(d, data, saved, avail)
                elif self.sig is None:
                    self.early.setdefault(name, []).append((data, saved, avail))

        def apply(self, d, data, saved, avail):
            if avail:
                s = data.get("state") if isinstance(data, dict) else data
                d.online = s == "online"
                self.note_motor(d, saved)
            elif isinstance(data, dict):
                # An empty "action" only means the button was released.
                d.state.update({k: v for k, v in data.items()
                                if not (k == "action" and v in ("", None))})
                self.note_changes(d, saved)
                self.note_motor(d, saved)
                seen = parse_seen(data.get("last_seen"))
                if seen or not saved:
                    d.heard = seen or time.time()
                if not saved:
                    d.problem = ""
                    for k in data:
                        want = self.pending.get((d.name, k))
                        if want and want[0] in (data[k], "TOGGLE"):
                            del self.pending[(d.name, k)]
            else:
                return
            self.refresh(d)

        def device_list(self, data, raw):
            sig = hashlib.sha1(raw).digest()
            if sig == self.sig:
                return
            old, new = self.devices, {}
            for item in data:
                if item.get("type") == "Coordinator":
                    continue
                d = Device(item)
                if d.name in old:
                    o = old[d.name]
                    d.state, d.heard = o.state, o.heard
                    d.online, d.problem = o.online, o.problem
                new[d.name] = d
            self.devices = new          # only now: a damaged list changes nothing
            self.sig = sig
            deep = [self.conf["base"] + "/" + n for n in self.devices if "/" in n]
            if deep:
                try:
                    self.broker.subscribe(deep + [t + "/availability" for t in deep])
                except OSError:
                    pass
            reopen = self.detail and self.detail["name"]
            self.rebuild()
            for name, msgs in self.early.items():
                if name in self.devices:
                    for m in msgs:
                        self.apply(self.devices[name], *m)
            self.early = {}
            if reopen:
                self.open_detail(reopen)

        def tick(self):
            self.root.after(15000, self.tick)
            for d in self.devices.values():
                self.refresh(d)
            if self.snapped and self.placed:
                sw, sh, _, y, _, h = self.desk.area()
                if (sw, sh, y, h) != self.placed:      # screen or taskbar changed
                    self.snap()
                elif ((self.grid.winfo_reqheight() > self.canvas.winfo_height()
                       or self.grid.winfo_reqwidth() > SNAP_WIDTH - 2)
                      and self.k > 0.45):
                    self.refit()
            if self.news.unsaved and time.time() - self.news.unsaved > 300:
                self.news.save_read()    # not at every page: that wears out an SD card
            self.ticks += 1
            if self.ticks % 4 == 0:
                self.draw_news()          # "5 min ago" must keep counting

        # ---- banner and login
        def say(self, text, ms=0):
            if text is None and self.connected and self.bridge == "offline":
                text = "Zigbee2MQTT is not running on the other Pi. Commands will not work."
            if text:
                text = " ".join(text.split())
                text = text[:197] + "..." if len(text) > 200 else text
                self.banner.configure(text=text)
                self.banner.pack(fill="x", before=self.wrap)
                self.refit()
                self.said += 1
                if ms:              # leave a later message alone
                    self.root.after(ms, lambda n=self.said: n == self.said and self.say(None))
            elif self.connected and self.banner.winfo_manager():
                self.banner.pack_forget()
                self.refit()

        def connect(self):
            if self.broker:
                self.broker.close()
            if not self.devices:
                self.empty.configure(text="Connecting...")
            self.broker = Broker(self.conf, self.q)
            self.broker.start()

        def login(self, why=None):
            w = tk.Toplevel(self.root, bg=CARD, padx=26, pady=22)
            w.title("Log in once")
            w.transient(self.root)
            w.resizable(False, False)
            tk.Label(w, text="Log in once", bg=CARD, fg=INK, font=self.f["t"],
                     anchor="w").grid(row=0, column=0, columnspan=2, sticky="w")
            tk.Label(w, bg=CARD, fg=MUTED, justify="left", wraplength=400, text=why or
                     "Enter the login of the Pi that runs Zigbee. The password is "
                     "used once and is not saved. After this, the program just opens."
                     ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 14))
            entries = {}
            for i, (k, name) in enumerate((("host", "Address"), ("user", "Username"),
                                           ("pw", "Password"))):
                tk.Label(w, text=name, bg=CARD, fg=INK).grid(
                    row=2 + i, column=0, sticky="w", pady=5)
                e = ttk.Entry(w, width=28, show="\u2022" if k == "pw" else "")
                e.insert(0, self.conf.get(k, ""))
                e.grid(row=2 + i, column=1, sticky="ew", padx=(14, 0), pady=5)
                entries[k] = e
            err = tk.Label(w, bg=CARD, fg=WARN, wraplength=400, justify="left")
            err.grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))
            btn = ttk.Button(w, text="Log in", style="Go.TButton")
            btn.grid(row=6, column=1, sticky="e", pady=(12, 0))

            def done(problem, conf):
                if problem:
                    if w.winfo_exists():
                        err.configure(text=problem)
                        btn.configure(state="normal", text="Log in")
                    return
                self.conf = conf
                save_json(CONF, conf)
                w.destroy()
                self.connect()

            def work(conf, pw):
                problem = None
                try:
                    first_login(conf["host"], conf["user"], pw)
                except subprocess.TimeoutExpired:
                    problem = "%s is not answering." % conf["host"]
                except Exception as e:  # shown to the user in the dialog
                    problem = str(e)
                self.q.put(("call", lambda: done(problem, conf)))

            def go(_=None):
                if str(btn["state"]) == "disabled":
                    return
                conf = dict(self.conf, host=entries["host"].get().strip(),
                            user=entries["user"].get().strip())
                pw = entries["pw"].get()
                if not (conf["host"] and conf["user"] and pw):
                    err.configure(text="Please fill in all three boxes.")
                    return
                err.configure(text="")
                btn.configure(state="disabled", text="Logging in...")
                threading.Thread(target=work, args=(conf, pw), daemon=True).start()
            btn.configure(command=go)
            w.bind("<Return>", go)
            w.protocol("WM_DELETE_WINDOW", self.quit)
            w.update_idletasks()
            x = self.root.winfo_rootx() + (self.root.winfo_width() - w.winfo_width()) // 2
            w.geometry("+%d+%d" % (max(0, x), self.root.winfo_rooty() + 120))
            entries["pw"].focus_set()

        def quit(self):
            if self.motors:
                self.save_motors()
            self.news.save_read()
            self.news.save_sync()
            if self.broker:
                self.broker.close()
            self.root.destroy()

    App().root.mainloop()


# ---------------------------------------------------------------- icon

ICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect width="64" height="64" rx="14" fill="#0b7f57"/>
<g stroke="#fff" stroke-width="4"><path d="M32 32 14 18M32 32 50 18M32 32v20"/></g>
<g fill="#fff"><circle cx="32" cy="32" r="8"/><circle cx="14" cy="18" r="6"/>
<circle cx="50" cy="18" r="6"/><circle cx="32" cy="51" r="6"/></g></svg>
"""


def install():
    if os.geteuid() == 0 and os.environ.get("SUDO_USER"):
        sys.exit("Please run this without sudo.")
    home = os.path.expanduser("~/.local/share/zigbee-panel")
    os.makedirs(home, exist_ok=True)
    prog, icon = os.path.join(home, "zigbee-panel.py"), os.path.join(home, "icon.svg")
    if keep_home(prog):
        print("Your own device names were saved in %s" % HOME)
    if os.path.realpath(__file__) != os.path.realpath(prog):
        shutil.copyfile(__file__, prog)
    with open(icon, "w") as f:
        f.write(ICON)
    entry = ("[Desktop Entry]\nType=Application\nName=%s\n"
             "Comment=Watch and control Zigbee devices\n"
             "Exec=/usr/bin/python3 \"%s\"\nIcon=%s\nTerminal=false\n"
             "Categories=Utility;\nStartupWMClass=ZigbeePanel\n" % (APP, prog, icon))
    try:
        desk = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True,
                              text=True).stdout.strip()
    except OSError:
        desk = ""
    desk = desk or os.path.expanduser("~/Desktop")
    for folder in (os.path.expanduser("~/.local/share/applications"), desk):
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "zigbee-panel.desktop")
        with open(path, "w") as f:
            f.write(entry)
        os.chmod(path, 0o755)
    # Tell XFCE this icon is trusted, so it opens without a warning.
    try:
        subprocess.run(["gio", "set", "-t", "string", path,
                        "metadata::xfce-exe-checksum",
                        hashlib.sha256(entry.encode()).hexdigest()],
                       capture_output=True)
    except OSError:
        pass
    print("Version %d installed." % VERSION)
    try:
        from PIL import ImageTk  # noqa: F401
        print("Photos in the news box: ready.")
    except ImportError:
        print("Photos in the news box need one more step. Run:\n"
              "  sudo apt install -y python3-pil.imagetk")
    print("Done. Double-click '%s' on your desktop." % APP)


if __name__ == "__main__":
    if "--install" in sys.argv:
        install()
    else:
        start_ui()
