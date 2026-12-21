#!/usr/bin/env python3
"""Build sport.ics from data/*.json.

Each data file is a JSON list of events:
  uid          unique id (without the @domain suffix)
  summary      "<code>: HOME v AWAY" style title
  start        local start "YYYY-MM-DDTHH:MM" + tz (IANA name, or "UTC") + minutes
     or date / end_date (inclusive) for all-day events
  location, description (optional)
  status       "confirmed" or "provisional"
  note         optional reason shown when provisional
  alarm        true -> 30-minute VALARM (timed events only)

No results or scores belong in this feed.

data/state.json tracks a content hash per UID so SEQUENCE and LAST-MODIFIED
only change when an event changes (calendar apps then pick up edits).
"""
import hashlib
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
STATE = DATA / "state.json"
OUT = ROOT / "sport.ics"
DOMAIN = "sport.mike-carr-f4s"

HEADER = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//mike-carr-f4s//sport//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    "X-WR-CALNAME:Sport",
    "X-WR-TIMEZONE:Pacific/Auckland",
    "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
    "X-PUBLISHED-TTL:PT1H",
]


def esc(text):
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def fold(line):
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return [line]
    out, cur, limit = [], b"", 75
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > limit:
            out.append(cur.decode("utf-8"))
            cur, limit = b"", 74
        cur += b
    out.append(cur.decode("utf-8"))
    return [out[0]] + [" " + s for s in out[1:]]


def utc(dt):
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load_events():
    events, seen = [], set()
    for path in sorted(DATA.glob("*.json")):
        if path.name == "state.json":
            continue
        for ev in json.loads(path.read_text(encoding="utf-8")):
            if ev["uid"] in seen:
                sys.exit(f"duplicate uid {ev['uid']} in {path.name}")
            seen.add(ev["uid"])
            events.append(ev)
    return events


def sort_key(ev):
    if "start" in ev:
        return datetime.fromisoformat(ev["start"]).replace(
            tzinfo=ZoneInfo(ev["tz"]) if ev["tz"] != "UTC" else timezone.utc
        ).astimezone(timezone.utc)
    return datetime.fromisoformat(ev["date"]).replace(tzinfo=timezone.utc)


def render(ev, seq, modified, stamp):
    lines = ["BEGIN:VEVENT", f"UID:{ev['uid']}@{DOMAIN}", f"DTSTAMP:{stamp}"]
    timed = "start" in ev
    if timed:
        tz = timezone.utc if ev["tz"] == "UTC" else ZoneInfo(ev["tz"])
        start = datetime.fromisoformat(ev["start"]).replace(tzinfo=tz)
        end = start + timedelta(minutes=ev["minutes"])
        lines += [f"DTSTART:{utc(start)}", f"DTEND:{utc(end)}"]
    else:
        d0 = date.fromisoformat(ev["date"])
        d1 = date.fromisoformat(ev.get("end_date", ev["date"])) + timedelta(days=1)
        lines += [f"DTSTART;VALUE=DATE:{d0:%Y%m%d}", f"DTEND;VALUE=DATE:{d1:%Y%m%d}",
                  "TRANSP:TRANSPARENT"]
    lines.append(f"SUMMARY:{esc(ev['summary'])}")
    provisional = ev.get("status") == "provisional"
    lines.append("STATUS:TENTATIVE" if provisional else "STATUS:CONFIRMED")
    lines += [f"SEQUENCE:{seq}", f"LAST-MODIFIED:{modified}"]
    if ev.get("location"):
        lines.append(f"LOCATION:{esc(ev['location'])}")
    desc = ev.get("description", "")
    if provisional:
        desc += ("\n" if desc else "") + "PROVISIONAL: " + ev.get("note", "details not yet confirmed")
    if desc:
        lines.append(f"DESCRIPTION:{esc(desc)}")
    if ev.get("alarm") and timed:
        lines += ["BEGIN:VALARM", f"UID:{ev['uid']}-alarm@{DOMAIN}", "ACTION:DISPLAY",
                  f"DESCRIPTION:{esc(ev['summary'])}", "TRIGGER:-PT30M", "END:VALARM"]
    lines.append("END:VEVENT")
    return lines


def main():
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    events = sorted(load_events(), key=sort_key)
    out = list(HEADER)
    new_state = {}
    for ev in events:
        h = hashlib.sha256(json.dumps(ev, sort_keys=True).encode()).hexdigest()[:16]
        prev = state.get(ev["uid"])
        if prev is None:
            seq, mod = ev.get("seq", 0), ev.get("modified", now)
        elif prev["hash"] != h:
            seq, mod = prev["seq"] + 1, now
        else:
            seq, mod = prev["seq"], prev["modified"]
        new_state[ev["uid"]] = {"hash": h, "seq": seq, "modified": mod}
        out += render(ev, seq, mod, mod)
    out.append("END:VCALENDAR")
    text = "".join(l + "\r\n" for line in out for l in fold(line))
    OUT.write_text(text, encoding="utf-8", newline="")
    STATE.write_text(json.dumps(new_state, indent=1, sort_keys=True) + "\n")
    print(f"{len(events)} events -> {OUT.name}")


if __name__ == "__main__":
    main()
