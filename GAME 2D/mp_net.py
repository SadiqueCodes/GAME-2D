"""Browser peer-to-peer networking for THE LAST KNIGHT 2-player co-op.

Uses PeerJS (WebRTC DataChannel) via a small JS bridge defined in web_template.tmpl.
All state here is independent of main.py so it can be imported safely under pygbag
(where main.py runs as __main__).
"""
import json
import random
import string

IS_WEB = False
try:
    import sys
    import platform as _platform
    IS_WEB = sys.platform == "emscripten"
except Exception:
    IS_WEB = False

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def new_room_code(length=5):
    if IS_WEB:
        try:
            code = sanitize_code(_platform.window.LKNet.roomCode(length))
            if len(code) == length:
                return code
        except Exception:
            pass
    return "".join(random.choice(CODE_ALPHABET) for _ in range(length))


def sanitize_code(text):
    out = ""
    for ch in str(text or "").upper():
        if ch in CODE_ALPHABET:
            out += ch
            if len(out) == 5:
                break
    return out


class NetClient:
    def __init__(self):
        self.available = False
        self.status = "offline"  # offline/idle/creating/waiting/connecting/connected/error
        self.role = None         # None / "host" / "guest"
        self.room = ""
        self.error = ""
        self.inbox = []
        self._last_code = ""
        self.tx = 0
        self.rx = 0
        if IS_WEB:
            try:
                self.available = bool(_platform.window.LKNet)
            except Exception:
                self.available = False

    def _call(self, name, *args):
        if not self.available:
            return None
        try:
            return getattr(_platform.window.LKNet, name)(*args)
        except Exception as e:
            self.error = str(e)
            return None

    def create_room(self, code):
        self.room = sanitize_code(code)
        self.role = "host"
        self.status = "creating"
        self.error = ""
        self.tx = 0
        self.rx = 0
        self.inbox.clear()
        self._call("create", self.room)

    def join_room(self, code):
        self.room = sanitize_code(code)
        self.role = "guest"
        self.status = "connecting"
        self.error = ""
        self.tx = 0
        self.rx = 0
        self.inbox.clear()
        self._call("join", self.room)

    def leave(self):
        self._call("leave")
        self.status = "idle"
        self.role = None
        self.room = ""
        self.error = ""
        self.tx = 0
        self.rx = 0
        self.inbox.clear()
        self._last_code = ""

    def send(self, obj):
        if self.status != "connected":
            return False
        try:
            ok = self._call("send", json.dumps(obj, separators=(",", ":")))
            if ok:
                self.tx += 1
            return bool(ok)
        except Exception:
            return False

    def poll(self):
        """Return list of JS events/messages received since last poll."""
        if not self.available:
            return []
        raw = self._call("poll")
        if not raw:
            return []
        try:
            items = json.loads(raw)
        except Exception:
            return []
        for item in items:
            t = item.get("type")
            d = item.get("data")
            if t == "status":
                self.status = str(d)
            elif t == "connected":
                self.status = "connected"
                self.error = ""
            elif t == "disconnected":
                self.status = "disconnected"
            elif t == "error":
                self.error = str(d)
                self.status = "error"
            elif t == "msg":
                if isinstance(d, str):
                    try:
                        d = json.loads(d)
                    except Exception:
                        continue
                if isinstance(d, dict):
                    self.rx += 1
                    self.inbox.append(d)
        return items

    def take_messages(self):
        msgs = self.inbox
        self.inbox = []
        return msgs

    # --- Room-code entry via hidden HTML input (mobile keyboard support) ---
    def focus_code_input(self, initial=""):
        self._call("focusCode", initial)

    def blur_code_input(self):
        self._call("blurCode")

    def read_code_input(self):
        val = self._call("getCode")
        if val is None:
            return self._last_code
        self._last_code = sanitize_code(val)
        return self._last_code

    def set_code(self, text):
        self._last_code = sanitize_code(text)
        self._call("setCode", self._last_code)

    def clear_code_input(self):
        self._last_code = ""
        self._call("setCode", "")

    def copy_text(self, text):
        self._call("copyText", text)

    def url_with_room(self, code):
        return self._call("inviteUrl", sanitize_code(code)) or ""

    def auto_join_room(self):
        try:
            return sanitize_code(_platform.window.LKNet.autoJoinRoom)
        except Exception:
            return ""


net = NetClient()
