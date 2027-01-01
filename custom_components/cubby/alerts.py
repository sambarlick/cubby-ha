"""Phone notifications with buttons, for things that need a grown-up.

Each notification has a tag, so it can be replaced or cleared on every phone
once it's answered, here or on Cubby's own grown-ups' page. Buttons come back
as mobile_app_notification_action events and are answered through Cubby's API,
so only View needs Cubby to be reachable from the phone.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from homeassistant.const import CONF_URL
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .api import CubbyError
from .const import CONF_MINUTES, CONF_NOTIFY, CONF_VIEW_URL, DEFAULT_MINUTES, LOW_SECONDS, NOTIFY_DEFAULTS, NOTIFY_TYPES
from .coordinator import CubbyConfigEntry, CubbyCoordinator

_LOGGER = logging.getLogger(__name__)
EVENT = "mobile_app_notification_action"
# Kinds of request from a child, and the setting that turns their notification on.
REQUEST_TYPES = {"time": "time", "store": "store", "idea": "idea", "show": "show"}


def enabled(options: dict[str, Any], kind: str) -> bool:
    """Whether one type of notification is turned on in Configure."""
    return bool(options.get(f"notify_{kind}", NOTIFY_DEFAULTS[kind]))


class CubbyAlerts:
    """Sends, replaces and clears Cubby's notifications, and answers their buttons."""

    def __init__(self, hass: HomeAssistant, entry: CubbyConfigEntry, coordinator: CubbyCoordinator) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinator = coordinator
        self.targets: list[str] = list(entry.options.get(CONF_NOTIFY) or [])
        self.minutes = int(entry.options.get(CONF_MINUTES) or DEFAULT_MINUTES)
        base = (entry.options.get(CONF_VIEW_URL) or entry.data[CONF_URL]).rstrip("/")
        self.view = f"{base}/parent"
        # tag -> {"targets": [...], "v": what was said}, kept over restarts so nothing is sent twice.
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"cubby.alerts.{entry.entry_id}")
        self.sent: dict[str, dict[str, Any]] = {}
        # child id -> the day and total that "Time nearly up" was last sent for, so it's sent once.
        self.low_sent: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def async_start(self) -> None:
        stored = await self._store.async_load() or {}
        self.sent = stored.get("sent", {})
        self.low_sent = stored.get("low", {})
        self.entry.async_on_unload(self.coordinator.async_add_listener(self._changed))
        self.entry.async_on_unload(self.hass.bus.async_listen(EVENT, self._pressed))
        self._changed()

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"sent": self.sent, "low": self.low_sent}, 2)

    # ---------- what should be showing ----------
    def _tag(self, kind: str, item: int | str) -> str:
        return f"cubby_{self.entry.entry_id}_{kind}_{item}"

    def _action(self, verb: str, kind: str, item: int | str) -> str:
        return f"CUBBY_{verb}_{kind}_{item}_{self.entry.entry_id}"

    def _buttons(self, kind: str, item: int | str, yes: str | None, no: str | None, verb: str = "YES",
                 link: tuple[str, str] | None = None) -> list[dict]:
        """Yes and No buttons, then View, or another page to open in View's place (title, address)."""
        out = []
        if yes:
            out.append({"action": self._action(verb, kind, item), "title": yes})
        if no:
            out.append({"action": self._action("NO", kind, item), "title": no})
        title, uri = link or ("View", self.view)
        out.append({"action": "URI", "title": title, "uri": uri})
        return out

    def _wanted(self) -> dict[str, dict[str, Any]]:
        """Every notification that should be on the phones now, by tag."""
        opts, c = self.entry.options, self.coordinator
        want: dict[str, dict[str, Any]] = {}
        for r in c.requests:
            kind = REQUEST_TYPES.get(r.get("kind"))
            if not kind or not enabled(opts, kind):
                continue
            who = f"{r.get('avatar') or ''} {r.get('name') or 'A child'}".strip()
            about = str(r.get("about") or "")
            link = None
            if kind == "time":
                title, msg, yes = f"{who} asked for more time", f"{about} Approve adds {self.minutes} minutes.", "Approve"
            elif kind == "store":
                title, msg, yes = f"{who} asked for a game", f"{r.get('title')}. {about}", "Approve"
            elif kind == "show":
                # Add puts the channel Cubby found on YouTube in Cubby. With none found, View to paste one.
                title, msg = f"{who} asked for a show", f"{r.get('title')}. {about}"
                ch = r.get("channel") or {}
                yes = "Add channel" if ch else None
                if r.get("scryer"):
                    yes = "Get it"      # not in Emby: yes also sends Scryer's match to Scryer
                if str(ch.get("url", "")).startswith("https://www.youtube.com/channel/"):
                    link = ("See channel", ch["url"])     # check it's the right one before Add
            else:
                title, msg, yes = f"{who} has a game idea", about or str(r.get("title") or ""), "Approve"
            want[self._tag(kind, r["id"])] = {
                # A new v sends it again, such as when Cubby's page picks Scryer's next match.
                "v": "1" + str((r.get("scryer") or {}).get("name") or ""), "title": title, "message": msg[:300],
                "actions": self._buttons(kind, r["id"], yes, "No", link=link)
            }
        if enabled(opts, "device"):
            for d in c.waiting_devices or []:
                msg = f"{d.get('kind') or 'A device'}, code {d.get('code') or '?'}, from {d.get('where') or 'somewhere unknown'}."
                want[self._tag("device", d["id"])] = {
                    "v": "1", "title": "A new device wants to use Cubby", "message": msg,
                    "actions": self._buttons("device", d["id"], "Approve", "Not this one"),
                }
        if enabled(opts, "wrong_pin") and c.wrong_pins:
            n = c.wrong_pins
            want[self._tag("pin", "new")] = {
                "v": str(n), "title": "Wrong grown-up PIN on a new device",
                "message": f"{n} wrong PIN{'s' if n > 1 else ''} in the last day, from devices nobody has approved.",
                "actions": self._buttons("pin", "new", None, None),
            }
        if enabled(opts, "time_low"):
            day = time.strftime("%Y-%m-%d")
            for kid_id, k in (c.data or {}).items():
                left = k.get("left")
                if not (k.get("ok") and left is not None and 0 < left <= LOW_SECONDS):
                    continue
                version = f"{day}_{k.get('total')}_{k.get('rest_left')}"
                tag = self._tag("low", kid_id)
                if tag not in self.sent and (not k.get("playing") or self.low_sent.get(str(kid_id)) == version):
                    continue        # only while they're playing, and once until time is added
                mins = max(1, round(left / 60))
                what = "until a break" if k.get("mode") == "hourly" else "left today"
                want[tag] = {
                    "v": self.sent.get(tag, {}).get("v", version), "low": (str(kid_id), version),
                    "title": f"{k.get('name')} has {mins} minute{'s' if mins > 1 else ''} {what}",
                    "message": f"Add gives {self.minutes} more minutes.",
                    "actions": self._buttons("low", kid_id, f"Add {self.minutes} min", None, verb="ADD"),
                }
        return want

    @callback
    def _changed(self) -> None:
        if self.coordinator.last_update_success:
            self.entry.async_create_background_task(self.hass, self._sync(), "cubby notifications")

    async def _sync(self) -> None:
        async with self._lock:
            await self._sync_now()

    async def _sync_now(self) -> None:
        want = self._wanted()
        now = time.time()
        for tag in [t for t in self.sent if t not in want]:
            if self.sent[tag].get("until", 0) > now:
                continue        # an error message, left up for a while so it can be read
            await self._clear(tag)
        for tag, n in want.items():
            if tag in self.sent and self.sent[tag]["v"] == n["v"]:
                continue
            if not self.targets:
                continue
            await self._send(tag, n)
            if "low" in n:
                self.low_sent[n["low"][0]] = n["low"][1]
        self._save()

    # ---------- talking to the phones ----------
    def _live(self, targets: list[str]) -> list[str]:
        return [t for t in targets if self.hass.services.has_service("notify", t)]

    async def _notify(self, targets: list[str], data: dict[str, Any]) -> None:
        for target in self._live(targets):
            try:
                await self.hass.services.async_call("notify", target, data, blocking=True)
            except Exception as err:  # noqa: BLE001 - one phone failing shouldn't stop the others
                _LOGGER.warning("Cubby couldn't notify %s: %s", target, err)

    async def _send(self, tag: str, n: dict[str, Any]) -> None:
        data = {
            "tag": tag, "group": "cubby", "channel": "Cubby", "actions": n["actions"],
            "clickAction": self.view, "url": self.view,     # tapping the notification: Android, then iPhone
        }
        await self._notify(self.targets, {"title": n["title"], "message": n["message"], "data": data})
        self.sent[tag] = {"targets": self.targets, "v": n["v"]}

    async def _clear(self, tag: str) -> None:
        old = self.sent.pop(tag, None)
        if old:
            await self._notify(old["targets"], {"message": "clear_notification", "data": {"tag": tag}})

    # ---------- buttons ----------
    @callback
    def _pressed(self, event: Event) -> None:
        parts = str(event.data.get("action", "")).split("_")
        if len(parts) != 5 or parts[0] != "CUBBY" or parts[4] != self.entry.entry_id:
            return
        _, verb, kind, item, _ = parts
        self.entry.async_create_background_task(self.hass, self._answer(verb, kind, item), "cubby answer")

    def request_kind(self, request_id: int) -> str | None:
        """The kind of a waiting request (time, store, idea or show), or None if it isn't waiting."""
        r = next((r for r in self.coordinator.requests if r.get("id") == request_id), None)
        return REQUEST_TYPES.get(r.get("kind")) if r else None

    async def answer(self, verb: str, kind: str, item: int) -> None:
        """Answer from an action, such as a dashboard button. Clears the notification on every phone.

        Errors are raised for the caller to show; nothing is sent to the phones."""
        body = self._body(verb, kind, str(item))
        if body is None:
            raise CubbyError("Nothing to answer")
        await self.coordinator.answer(body)
        async with self._lock:
            await self._clear(self._tag(kind, item))
            self._save()

    def _body(self, verb: str, kind: str, item: str) -> dict[str, Any] | None:
        if kind in REQUEST_TYPES:
            body: dict[str, Any] = {"action": "request", "request": int(item), "answer": "yes" if verb == "YES" else "no"}
            if kind == "time" and verb == "YES":
                body["minutes"] = self.minutes
            if kind == "show" and verb == "YES":
                r = next((r for r in self.coordinator.requests if r.get("id") == int(item)), None)
                if r and r.get("scryer"):
                    body["scryer"] = True
            return body
        if kind == "device":
            return {"action": "device", "device": int(item), "answer": "approve" if verb == "YES" else "remove"}
        if kind == "low" and verb == "ADD":
            return {"action": "bonus", "id": int(item), "minutes": self.minutes}
        return None

    async def _answer(self, verb: str, kind: str, item: str) -> None:
        tag = self._tag(kind, item)
        body = self._body(verb, kind, item)
        if body is None:
            return
        try:
            await self.coordinator.answer(body)
        except CubbyError as err:
            # Say what went wrong in place of the old notification, such as "already answered".
            # If it's still waiting, the next check puts the buttons back so it can be tried again.
            # It replaces the old notification on every phone, and is cleared there after 10 minutes.
            async with self._lock:
                old = self.sent.pop(tag, None)
                targets = old["targets"] if old else self.targets
                await self._notify(targets, {
                    "title": "Cubby couldn't do that", "message": str(err),
                    "data": {"tag": tag, "group": "cubby", "channel": "Cubby"},
                })
                self.sent[tag] = {"targets": targets, "v": "error", "until": time.time() + 600}
                self._save()
            return
        async with self._lock:
            await self._clear(tag)
            self._save()
