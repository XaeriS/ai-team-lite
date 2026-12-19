"""What the phone should show, kept on disk so nothing is lost (V2-8).

Each message is an item with the text it should have now ("text") and the text the phone has ("shown"). The bridge
(app/telegram.py) sends or edits until the two are the same. Closing a card only changes its text: a message that never
left the PC is then simply dropped. Saved per project in <project>/.aiteam/phone.json.

An item: link (the code in its buttons), slug, kind ("card", "alert", "note"), item (the id of the card in the chat), key
(which request it is), text, buttons, mid (Telegram's message number, None until sent), shown, open, ts.
`old` remembers the links of closed messages, so an old button can say what became of the request.
"""
from __future__ import annotations

import logging
import threading
import time
import uuid

from . import projects, safefile

TEXT_LIMIT = 3700      # Telegram allows 4096; room stays for the closing line
OLD_KEPT = 200         # closed links remembered
log = logging.getLogger("telegram")


def file_of(slug: str):
    return projects.project_dir(slug) / projects.META / "phone.json"


class Outbox:
    def __init__(self):
        self.lock = threading.RLock()
        self.items: list[dict] = []
        self.old: dict[str, dict] = {}     # link -> {slug, key, why: "answered" | "closed" | "moved"}
        self.loaded: set[str] = set()

    # ------------------------------------------------------------------ disk
    def read(self, slug: str) -> list[dict]:
        """The saved items of a project (once); its closed links go to `old`."""
        self.loaded.add(slug)
        data = safefile.read_json(file_of(slug), {})
        if not isinstance(data, dict):
            return []
        old = data.get("old") if isinstance(data.get("old"), dict) else {}
        self.old.update({k: v for k, v in old.items() if isinstance(v, dict)})
        need = {"link", "kind", "item", "key", "text", "open", "ts"}
        return [{"buttons": [], "mid": None, "shown": "", "extra": {}, **i, "slug": slug}
                for i in data.get("items") or [] if isinstance(i, dict) and need <= i.keys()]

    def save(self, slug: str) -> None:
        with self.lock:
            items = [i for i in self.items if i["slug"] == slug]
            old = {k: v for k, v in self.old.items() if v.get("slug") == slug}
            try:
                f = file_of(slug)
                if not f.parent.parent.exists() or not (items or old or f.exists()):
                    return   # a deleted project's folder is never made again
                safefile.write_json(f, {"items": items, "old": old})
            except (OSError, ValueError) as e:
                log.warning("could not save the phone messages of %s: %s", slug, e)

    def clear(self) -> None:
        with self.lock:
            for slug in self.loaded:
                try:
                    file_of(slug).unlink(missing_ok=True)
                except (OSError, ValueError):
                    pass
            self.items, self.old, self.loaded = [], {}, set()

    # ------------------------------------------------------------------ changes (each one is saved)
    def add(self, slug: str, kind: str, item: str, text: str, buttons=None, key: str = "", link: str = "",
            extra: dict | None = None, ts: float = 0) -> dict:
        m = {"link": link or uuid.uuid4().hex[:12], "slug": slug, "kind": kind, "item": item, "key": key,
             "text": text[:TEXT_LIMIT], "buttons": buttons or [], "mid": None, "shown": "", "open": True,
             "ts": ts or time.time(), "extra": extra or {}}
        with self.lock:
            self.items.append(m)
            self.save(slug)
        return m

    def close(self, m: dict, note: str, why: str = "closed") -> None:
        with self.lock:
            if not m["open"]:
                return
            m["open"] = False
            m["text"] += "\n\n" + note
            self.old[m["link"]] = {"slug": m["slug"], "key": m["key"], "why": why}
            for link in list(self.old)[:-OLD_KEPT]:
                del self.old[link]
            if m["mid"] is None and not m.get("sending"):
                self.items.remove(m)   # it never reached the phone: nothing to tell
            self.save(m["slug"])

    def remove(self, m: dict) -> None:
        with self.lock:
            if m in self.items:
                self.items.remove(m)
                self.save(m["slug"])

    def moved(self, slug: str, key: str) -> None:
        """The same request is asked again: the buttons of its closed messages say so."""
        with self.lock:
            for o in self.old.values():
                if o.get("slug") == slug and o.get("key") == key and o.get("why") == "closed":
                    o["why"] = "moved"

    def find(self, **want) -> dict | None:
        with self.lock:
            return next((m for m in self.items if m["open"] and all(m.get(k) == v for k, v in want.items())), None)

    def todo(self) -> list[dict]:
        """Items the phone does not show yet as they should be, oldest first."""
        with self.lock:
            return [m for m in self.items if m["mid"] is None or m["text"] != m["shown"]]
