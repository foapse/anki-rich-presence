"""Anki Rich Presence: shows what you're doing in Anki as your Discord activity."""

from __future__ import annotations

import random
import threading
import time
from typing import Optional

from aqt import gui_hooks, mw
from aqt.qt import QTimer
from aqt.utils import tooltip

from .discord_ipc import DiscordAPIError, DiscordIPC, DiscordIPCError
from .languages import Language, detect_language

ADDON = __name__
MIN_SEND_INTERVAL = 4.0  # Discord allows 5 activity updates per 20 seconds
RECONNECT_INTERVAL = 15.0
REJECTED_RETRY_INTERVAL = 60.0
KEEPALIVE_INTERVAL = 60.0  # also detects a closed Discord
POLL_INTERVAL_MS = 2000

DEFAULT_ICON = "https://raw.githubusercontent.com/ankitects/anki/main/qt/installer/app/resources/anki.png"

# "Playing Anki" / "Listening to Anki" / "Watching Anki" / "Competing in Anki"
ACTIVITY_TYPES = {"playing": 0, "listening": 2, "watching": 3, "competing": 5}

WINDOW_ACTIVITIES = {
    "AddCards": "adding",
    "Browser": "browsing",
    "EditCurrent": "editing",
    "NewDeckStats": "stats",
    "DeckStats": "stats",
    "DeckOptionsDialog": "options",
    "FilteredDeckConfigDialog": "options",
    "Preferences": "options",
    "AddonsDialog": "addons",
}
STATE_ACTIVITIES = {"review": "review", "overview": "overview", "deckBrowser": "idle"}
# Activities that show the deck name and flag
DECK_ACTIVITIES = {"review", "overview", "adding"}
# Switching between these keeps the timer running
STUDY_ACTIVITIES = {"review", "overview"}

FALLBACK_PHRASES = {
    "review": "Is learning",
    "overview": "Is about to study",
    "idle": "Browsing decks",
    "adding": "Is adding cards",
    "browsing": "Is browsing cards",
    "editing": "Is editing a card",
    "stats": "Is checking stats",
    "options": "Is changing settings",
    "addons": "Is managing add-ons",
}


def log(message: str) -> None:
    print(f"[Anki Rich Presence] {message}")


def clip(text: str) -> str:
    """Discord requires 2 to 128 characters per text field."""
    text = " ".join(text.split())
    if len(text) > 128:
        text = text[:127] + "…"
    return text.ljust(2, "\u200b")


class PresenceWorker(threading.Thread):
    def __init__(self, client_id: str) -> None:
        super().__init__(name="AnkiRichPresence", daemon=True)
        self.client_id = client_id
        self._ipc = DiscordIPC(client_id)
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._activity: Optional[dict] = None
        self._dirty = False
        self._stopping = False

    def update(self, activity: Optional[dict]) -> None:
        with self._lock:
            if activity == self._activity:
                return
            self._activity = activity
            self._dirty = True
        self._wake.set()

    def stop(self) -> None:
        self._stopping = True
        self._wake.set()

    def run(self) -> None:
        last_sent = 0.0
        reported_offline = False
        while not self._stopping:
            self._wake.clear()

            if not self._ipc.connected:
                try:
                    self._ipc.connect()
                except DiscordAPIError as e:
                    log(f"Discord rejected the connection: {e}")
                    notify(f"Discord rejected the client ID: {e}")
                    self._wake.wait(REJECTED_RETRY_INTERVAL)
                    continue
                except DiscordIPCError as e:
                    if not reported_offline:
                        log(f"Waiting for Discord... ({e})")
                        reported_offline = True
                    self._wake.wait(RECONNECT_INTERVAL)
                    continue
                log("Connected to Discord")
                reported_offline = False
                with self._lock:
                    self._dirty = True

            with self._lock:
                dirty = self._dirty
            if not dirty:
                if not self._wake.wait(KEEPALIVE_INTERVAL):
                    with self._lock:
                        self._dirty = True
                continue

            wait = MIN_SEND_INTERVAL - (time.monotonic() - last_sent)
            if wait > 0:
                self._wake.wait(wait)
                continue

            with self._lock:
                activity = self._activity
                self._dirty = False
            try:
                self._ipc.set_activity(activity)
            except DiscordAPIError as e:
                log(f"Discord rejected the activity: {e}")
                if activity and "type" in activity:
                    activity = {k: v for k, v in activity.items() if k != "type"}
                    try:
                        self._ipc.set_activity(activity)
                    except (DiscordAPIError, DiscordIPCError) as e2:
                        log(f"Fallback without activity type failed too: {e2}")
            except DiscordIPCError as e:
                log(f"Lost connection to Discord: {e}")
                with self._lock:
                    self._dirty = True
            last_sent = time.monotonic()

        self._ipc.close()


def notify(message: str) -> None:
    mw.taskman.run_on_main(lambda: tooltip(f"Anki Rich Presence: {message}", period=6000))


class Presence:
    def __init__(self) -> None:
        self.config: dict = {}
        self.worker: Optional[PresenceWorker] = None
        self.rotate_timer: Optional[QTimer] = None
        self.poll_timer: Optional[QTimer] = None
        self.activity: Optional[str] = None
        self.deck_name: Optional[str] = None
        self.session: Optional[str] = None  # the timer restarts when this changes
        self.started_at = int(time.time())
        self.language: Optional[Language] = None
        self.phrase = ""
        self.warned_missing_id = False

    def start(self) -> None:
        self.config = mw.addonManager.getConfig(ADDON) or {}
        client_id = str(self.config.get("client_id") or "").strip()
        if not client_id:
            if not self.warned_missing_id:
                self.warned_missing_id = True
                tooltip("Anki Rich Presence: set your Discord client_id in the add-on config.", period=8000)
            self.shutdown()
            return

        if self.worker is None or self.worker.client_id != client_id:
            self.stop_worker()
            self.worker = PresenceWorker(client_id)
            self.worker.start()

        self.setup_timers()
        self.poll()
        self.refresh()

    def stop_worker(self) -> None:
        if self.worker is not None:
            self.worker.stop()
            self.worker.join(timeout=1.0)
            self.worker = None

    def shutdown(self) -> None:
        for timer in (self.rotate_timer, self.poll_timer):
            if timer is not None:
                timer.stop()
        self.stop_worker()

    def on_config_updated(self, _config: dict) -> None:
        self.start()
        if self.activity is not None:
            self.language = self.detect_language()
            self.phrase = self.pick_phrase()
            self.refresh()

    def setup_timers(self) -> None:
        if self.poll_timer is None:
            self.poll_timer = QTimer(mw)
            self.poll_timer.timeout.connect(self.poll)
        self.poll_timer.start(POLL_INTERVAL_MS)

        if self.rotate_timer is None:
            self.rotate_timer = QTimer(mw)
            self.rotate_timer.timeout.connect(self.rotate_phrase)
        self.rotate_timer.stop()
        minutes = float(self.config.get("phrase_rotation_minutes") or 0)
        if minutes > 0:
            self.rotate_timer.start(int(minutes * 60_000))

    def poll(self, *_args: object) -> None:
        if self.worker is None or mw.col is None:
            return
        window = mw.app.activeWindow()
        activity = WINDOW_ACTIVITIES.get(type(window).__name__) if window is not None else None
        if activity is None:
            if window is None and self.activity is not None:
                return  # Anki is in the background
            activity = STATE_ACTIVITIES.get(mw.state)
            if activity is None:
                return
        self.set_activity(activity)

    def set_activity(self, activity: str) -> None:
        deck = mw.col.decks.current()["name"] if activity in DECK_ACTIVITIES else None
        if activity == self.activity and deck == self.deck_name:
            return

        session = f"deck:{deck}" if activity in STUDY_ACTIVITIES else activity
        if session != self.session:
            self.session = session
            self.started_at = int(time.time())

        self.activity = activity
        self.deck_name = deck
        self.language = self.detect_language()
        self.phrase = self.pick_phrase()
        self.refresh()

    def rotate_phrase(self) -> None:
        if self.activity is not None:
            self.phrase = self.pick_phrase()
            self.refresh()

    def detect_language(self) -> Optional[Language]:
        return detect_language(self.deck_name, self.config) if self.deck_name else None

    def pick_phrase(self) -> str:
        if self.activity is None:
            return ""
        phrases = (self.config.get("activities") or {}).get(self.activity) or []
        options = [p for p in phrases if isinstance(p, str) and p.strip()]
        if not self.language:
            options = [p for p in options if "{lang}" not in p]
        options = options or [FALLBACK_PHRASES[self.activity]]
        fresh = [p for p in options if p != self.phrase] or options
        return random.choice(fresh)

    def build_activity(self) -> Optional[dict]:
        if self.activity is None:
            return None
        if self.activity == "idle" and not self.config.get("show_when_idle", True):
            return None

        lang = self.language
        assets = {
            "large_image": self.config.get("anki_icon") or DEFAULT_ICON,
            "large_text": "Anki",
        }
        if lang and lang.flag_url:
            assets["small_image"] = lang.flag_url
            assets["small_text"] = lang.name

        activity: dict = {
            "details": clip(self.phrase.replace("{lang}", lang.name if lang else "")),
            "assets": assets,
            "timestamps": {"start": self.started_at},
        }
        if self.deck_name and self.config.get("show_deck_name", True):
            activity["state"] = clip(self.deck_name.replace("::", " › "))

        kind = str(self.config.get("activity_type") or "playing").strip().lower()
        if ACTIVITY_TYPES.get(kind, 0):
            activity["type"] = ACTIVITY_TYPES[kind]
        return activity

    def refresh(self) -> None:
        if self.worker is not None:
            self.worker.update(self.build_activity())


presence = Presence()
gui_hooks.profile_did_open.append(presence.start)
gui_hooks.profile_will_close.append(presence.shutdown)
gui_hooks.state_did_change.append(presence.poll)
mw.addonManager.setConfigUpdatedAction(ADDON, presence.on_config_updated)
