"""Home Assistant link: flash room lights when the screen spikes bright.

Watches the same screen capture as the "screen" effect.  When the picture
gets much brighter than it just was (a strobe in a rave video), the
configured entities go on; they go off again when the spike is over.  Calls
go through Home Assistant's REST API with a long-lived access token.

Switching is limited to `max_rate` flashes per second (Shelly relays cope
with strobe rates).  The lights get back the state they had when flashing
was switched on.
"""

from __future__ import annotations

import http.client
import json
import logging
import socket
import threading
import time
import urllib.parse

log = logging.getLogger("neorgb.ha")

MIN_ON = 0.04           # s a flash stays on at least, so the lamp lights up visibly
MAX_FLASH = 0.2         # s a flash stays on at most, even if the picture stays bright
NO_FRAME_RESTORE = 2.0  # s without screen frames before the lights get their state back
TOP = 0.25              # share of the brightest pixels the level is taken from


def highlight(frame: bytes) -> float:
    """Brightness of the brightest quarter of the picture, 0..1.

    Light beams and strobes rarely fill the screen; a dark crowd below them
    must not average them away.
    """
    n = len(frame) // 3
    if not n:
        return 0.0
    r, g, b = frame[0::3], frame[1::3], frame[2::3]
    lum = sorted(54 * r[i] + 183 * g[i] + 19 * b[i] for i in range(n))   # Rec. 709, x256
    k = max(1, int(n * TOP))
    return sum(lum[-k:]) / (k * 255.0 * 256)


class SpikeDetector:
    """Decides from a stream of brightness values whether the light is on.

    Only short peaks flash: the picture has to jump well above where it just
    was *and* reach `threshold` (0..100 % of `highlight()`).  The light then
    stays on for the peak, at most MAX_FLASH, and the next flash needs the
    picture to come down first.  A long bright stretch therefore gives at
    most one flash at its start, not a lit room.
    """

    def __init__(self, threshold: float = 54, max_rate: float = 10) -> None:
        self.baseline: float | None = None
        self.on = False
        self.armed = True
        self.on_since = 0.0
        self.last_switch = -1e9
        self.last_t: float | None = None
        self.configure(threshold, max_rate)

    def configure(self, threshold: float, max_rate: float) -> None:
        # tuned on a rave video: calm stage ~38 %, beams all over ~60 %; default 54 %
        self.bright = max(0.05, min(1.0, float(threshold) / 100.0))   # a peak must reach this
        self.delta = max(0.06, 0.28 * self.bright)   # and jump this far above the recent picture
        self.gap = 1.0 / max(0.5, min(20.0, float(max_rate))) / 2   # on+off = one flash

    def step(self, lum: float, t: float) -> bool:
        dt = 0.05 if self.last_t is None else max(0.0, min(0.5, t - self.last_t))
        self.last_t = t
        if self.baseline is None:
            self.baseline = lum
        base = self.baseline
        rise = lum - base
        if not self.armed and (lum < self.bright - 0.05 or rise < self.delta * 0.5):
            self.armed = True                  # picture came down again: ready for the next peak
        if not self.on:
            want = self.armed and lum >= self.bright and rise >= self.delta
        else:
            held = t - self.on_since
            want = held < MIN_ON or (held < MAX_FLASH and lum >= self.bright - 0.05 and rise >= self.delta * 0.5)
        if want != self.on and t - self.last_switch >= self.gap:
            self.on = want
            self.last_switch = t
            if want:
                self.on_since = t
                self.armed = False
        # dark follows fast, bright a bit slower: a strobe barely lifts the baseline,
        # a fade-in over a second or more never gets far enough ahead of it to flash
        tau = 0.25 if lum < base else 0.5
        self.baseline = base + (lum - base) * min(1.0, dt / tau)
        return self.on


class HAClient:
    """Minimal Home Assistant REST client with a kept-alive connection."""

    def __init__(self, url: str, token: str, timeout: float = 3.0) -> None:
        u = urllib.parse.urlsplit(url.strip().rstrip("/") if "://" in url else "http://" + url.strip().rstrip("/"))
        self.https = u.scheme == "https"
        self.host = u.hostname or ""
        self.port = u.port or (443 if self.https else 8123)
        self.prefix = u.path.rstrip("/")
        self.token = token.strip()
        self.timeout = timeout
        self.conn: http.client.HTTPConnection | None = None

    def _request(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        for attempt in (0, 1):    # a kept-alive connection may have been closed by the server
            if self.conn is None:
                cls = http.client.HTTPSConnection if self.https else http.client.HTTPConnection
                self.conn = cls(self.host, self.port, timeout=self.timeout)
            try:
                if self.conn.sock is None:
                    self.conn.connect()
                    # small requests back to back: do not let Nagle hold them back
                    self.conn.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self.conn.request(method, self.prefix + path, body=data, headers=headers)
                r = self.conn.getresponse()
                raw = r.read()
            except (OSError, http.client.HTTPException):
                self.close()
                if attempt:
                    raise
                continue
            if r.status == 401:
                raise PermissionError("Home Assistant lehnt den Token ab")
            if r.status == 404:
                raise LookupError(f"{path} nicht gefunden")
            if r.status >= 400:
                raise RuntimeError(f"Home Assistant antwortet {r.status}")
            return json.loads(raw) if raw else None
        return None

    def close(self) -> None:
        if self.conn is not None:
            try:
                self.conn.close()
            except OSError:
                pass
        self.conn = None

    def ping(self) -> None:
        self._request("GET", "/api/")

    def state(self, entity: str) -> dict:
        return self._request("GET", f"/api/states/{entity}")

    def switch(self, entities: list[str], on: bool) -> None:
        by_domain: dict[str, list[str]] = {}
        for e in entities:
            by_domain.setdefault(e.split(".", 1)[0], []).append(e)
        for dom, ids in by_domain.items():
            if dom not in ("switch", "light", "input_boolean", "fan"):
                dom = "homeassistant"
            self._request("POST", f"/api/services/{dom}/turn_{'on' if on else 'off'}", {"entity_id": ids})


def parse_entities(text) -> list[str]:
    if isinstance(text, list):
        items = text
    else:
        items = str(text or "").replace(",", " ").split()
    out = []
    for e in items:
        e = str(e).strip().lower()
        if "." in e and e not in out:
            out.append(e)
    return out


class HAFlash(threading.Thread):
    """Runs in the daemon; reads the screen and drives the lights."""

    def __init__(self, daemon) -> None:
        super().__init__(daemon=True, name="ha-flash")
        self.d = daemon
        self.stop_evt = threading.Event()
        self.kick = threading.Event()
        self.det = SpikeDetector()
        self.client: HAClient | None = None
        self.client_key = ("", "")
        self.restore: dict[str, str] = {}   # entity -> state before flashing started
        self.entities: list[str] = []
        self.active = False
        self.sent: bool | None = None
        self.want: bool | None = None
        self.level = 0.0
        self.flashes = 0
        self.error = ""
        self.test_result: dict | None = None
        self.send_lock = threading.Condition()
        self.sender = threading.Thread(target=self._send_loop, daemon=True, name="ha-send")

    # ---- config
    def cfg(self) -> dict:
        return self.d.cfg.snapshot().get("homeassistant", {})

    def _client(self, c: dict) -> HAClient:
        key = (c.get("url", ""), c.get("token", ""))
        if self.client is None or key != self.client_key:
            if self.client:
                self.client.close()
            self.client = HAClient(*key)
            self.client_key = key
        return self.client

    def describe(self) -> dict:
        return {"active": self.active, "on": bool(self.sent), "level": round(self.level, 3),
                "baseline": round(self.det.baseline or 0.0, 3), "flashes": self.flashes, "error": self.error,
                "screen_error": self.d.engine.screen.error if self.active else "", "test": self.test_result}

    # ---- main loop
    def run(self) -> None:
        self.sender.start()
        last_frame = None
        last_frame_t = 0.0
        while not self.stop_evt.is_set():
            c = self.cfg()
            enabled = bool(c.get("enabled")) and bool(c.get("url")) and bool(c.get("token")) \
                and bool(parse_entities(c.get("entities")))
            if enabled != self.active:
                self._activate() if enabled else self._deactivate()
                if self.active != enabled:      # could not read the lights yet: try again later
                    self.stop_evt.wait(5)
                    continue
            if not self.active:
                self.kick.wait(1.0)
                self.kick.clear()
                continue
            self.det.configure(c.get("threshold", 54), c.get("max_rate", 10))
            now = time.monotonic()
            frame = self.d.engine.screen.frame()
            if frame is not None and frame is not last_frame:
                last_frame, last_frame_t = frame, now
                self.level = highlight(frame)
                self._want(self.det.step(self.level, now))
            elif now - last_frame_t > NO_FRAME_RESTORE:
                self._want(False)
            self.stop_evt.wait(0.01)
        self._deactivate()
        with self.send_lock:
            self.send_lock.notify_all()
        self.sender.join(3)

    def _activate(self) -> None:
        c = self.cfg()
        ents = parse_entities(c.get("entities"))
        try:
            cl = self._client(c)
            self.restore = {e: cl.state(e).get("state", "off") for e in ents}
        except Exception as e:  # noqa: BLE001
            self.error = str(e)
            log.warning("ha: %s", e)
            return
        self.error = ""
        self.entities = ents
        self.det = SpikeDetector(c.get("threshold", 54), c.get("max_rate", 10))
        self.sent = None
        self.active = True
        self._want(False)
        log.info("ha: Blitzen an für %s", ", ".join(ents))

    def _deactivate(self) -> None:
        if not self.active:
            return
        self.active = False
        with self.send_lock:
            self.want = None   # sender: restore
            self.send_lock.notify_all()
        deadline = time.monotonic() + 3
        while self.restore and time.monotonic() < deadline:
            time.sleep(0.05)
        log.info("ha: Blitzen aus")

    def _want(self, on: bool) -> None:
        with self.send_lock:
            if self.want != on:
                self.want = on
                self.send_lock.notify_all()

    # ---- sender: newest wish wins, never blocks the detector
    def _send_loop(self) -> None:
        while True:
            with self.send_lock:
                while True:
                    want = self.want
                    if want is None and self.restore:
                        break                       # restore pending
                    if want is not None and want != self.sent:
                        break
                    if self.stop_evt.is_set():
                        return
                    self.send_lock.wait(0.5)
            cl = self.client
            if cl is None:
                continue
            try:
                if want is None:      # back to how the lights were
                    on = [e for e, s in self.restore.items() if s == "on"]
                    off = [e for e, s in self.restore.items() if s != "on"]
                    if on:
                        cl.switch(on, True)
                    if off:
                        cl.switch(off, False)
                    self.restore = {}
                    self.sent = None
                    continue
                cl.switch(self.entities, want)
                if want:
                    self.flashes += 1
                self.sent = want
                self.error = ""
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
                log.warning("ha: %s", e)
                if want is None:
                    self.restore = {}
                self.stop_evt.wait(1.0)

    def reload(self) -> None:
        if self.active:
            self._deactivate()
        self.kick.set()

    def close(self) -> None:
        self.stop_evt.set()
        self.kick.set()
        self.join(5)
        if self.client:
            self.client.close()


def test_connection(url: str, token: str, entities) -> dict:
    cl = HAClient(url, token)
    try:
        cl.ping()
        found = {}
        for e in parse_entities(entities):
            try:
                st = cl.state(e)
                found[e] = {"name": st.get("attributes", {}).get("friendly_name") or e, "state": st.get("state")}
            except LookupError:
                found[e] = {"name": e, "state": "missing"}
        return {"ok": True, "entities": found}
    finally:
        cl.close()
