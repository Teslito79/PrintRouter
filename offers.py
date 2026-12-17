"""Offers (2026-12-17_01, Tesla: "offers for big orders or from other companies that need an offer, everything is
manual"): a written record staff can find again. No price list, no pricing, no printing.

Each offer is a folder `Walk-in\\Offers\\O12\\` next to `Walk-in\\Open`, holding `offer.json` (written safely) and the
customer's design or sample files (copied in, never moved). Numbers go O1, O2, … and are never reused: offers are
never deleted. Fields: number, created, changed, status (open / accepted / declined), status_date, customer (the
key in walkin_customers.json, or None), company, name, phone, email, wants, offered, price (a number or None),
files (names). Offers never count toward spending or loyalty and write nothing to print_log.csv, Inventory or
sales_log.csv.
"""
import datetime
import json
import os
import re
import shutil
import threading
import uuid
from pathlib import Path

import walkin_orders as wo

OFFER_FILE = "offer.json"
STATUSES = ("open", "accepted", "declined")
STATUS_TEXT = {"open": "Open", "accepted": "Accepted", "declined": "Declined"}
FIELDS = ("company", "name", "phone", "email", "wants", "offered", "price", "status")
LOCK = threading.RLock()


def offers_dir():
    return wo.base_dir() / "Offers"


def folder_number(name):
    m = re.fullmatch(r"O(\d+)", name)
    return int(m.group(1)) if m else None


def next_number():
    """One more than the highest number ever given (folders are never deleted, so a number is never reused)."""
    try:
        used = [folder_number(d.name) for d in offers_dir().iterdir() if d.is_dir()]
    except OSError:
        used = []
    return max([n for n in used if n] + [0]) + 1


def load(folder):
    data = json.loads((Path(folder) / OFFER_FILE).read_text(encoding="utf-8"))
    data["_folder"] = Path(folder)
    return data


def list_all():
    """Every offer, newest first."""
    out = []
    try:
        folders = list(offers_dir().iterdir())
    except OSError:
        return out
    for d in folders:
        if d.is_dir() and folder_number(d.name) and (d / OFFER_FILE).is_file():
            try:
                out.append(load(d))
            except (OSError, ValueError):
                continue
    return sorted(out, key=lambda o: o["number"], reverse=True)


def get(number):
    return load(offers_dir() / f"O{number}")


def save(offer):
    """offer.json written safely; `files` follows what is in the folder."""
    offer["files"] = [p.name for p in files(offer)]
    wo._write_json(offer["_folder"] / OFFER_FILE, {k: v for k, v in offer.items() if not k.startswith("_")})


def clean(fields):
    """The form's values as stored: phone and email cleaned as everywhere, text trimmed."""
    out = {k: fields.get(k) for k in FIELDS}
    for k in ("company", "name"):
        out[k] = " ".join(str(out[k] or "").split())
    out["phone"] = wo.norm_phone(out["phone"] or "")
    out["email"] = wo.norm_email(out["email"] or "")
    for k in ("wants", "offered"):
        out[k] = str(out[k] or "").strip()
    out["status"] = out["status"] if out["status"] in STATUSES else "open"
    return out


def problem(fields):
    """Why the offer can't be saved yet, or ""."""
    if not (fields.get("company", "").strip() or fields.get("name", "").strip() or wo.norm_phone(fields.get("phone", ""))
            or wo.norm_email(fields.get("email", ""))):
        return "Type a company, name, phone or email (or pick a customer)"
    if not str(fields.get("wants") or "").strip():
        return "Write what they want"
    if str(fields.get("price") or "").strip() and wo.typed_price(fields["price"]) is None:
        return "Type the price, for example 450.00, or leave it empty"
    return ""


def create(fields, customer=None):
    """The first Save: the next number, its folder and offer.json. Returns the offer."""
    with LOCK:
        number = next_number()
        folder = offers_dir() / f"O{number}"
        folder.mkdir(parents=True)
        stamp = wo.now()
        offer = dict(clean(fields), number=number, created=stamp, changed=stamp, customer=customer, files=[],
                     _folder=folder)
        offer["price"] = wo.typed_price(fields.get("price")) if str(fields.get("price") or "").strip() else None
        offer["status_date"] = stamp if offer["status"] != "open" else None
        save(offer)
        return offer


def update(offer, fields, customer=None):
    """A later Save: every field, `changed` now; status_date when the status changes."""
    with LOCK:
        new = clean(fields)
        if new["status"] != offer.get("status"):
            offer["status_date"] = wo.now() if new["status"] != "open" else None
        offer.update(new)
        offer["price"] = wo.typed_price(fields.get("price")) if str(fields.get("price") or "").strip() else None
        offer["customer"] = customer
        offer["changed"] = wo.now()
        save(offer)
        return offer


def set_status(offer, status):
    """Accepted / Declined from the list (and Open again): only the status, with the date."""
    with LOCK:
        offer = load(offer["_folder"])
        offer["status"] = status
        offer["status_date"] = wo.now() if status != "open" else None
        offer["changed"] = wo.now()
        save(offer)
        return offer


# ------------------------------------------------------------------ showing and finding

def number_text(offer):
    return f"O{offer['number']}"


def who(offer):
    """Company, else name, else phone, else email."""
    return offer.get("company") or offer.get("name") or offer.get("phone") or offer.get("email") or "-"


def first_line(text, width=60):
    line = (str(text or "").strip().splitlines() or [""])[0].strip()
    return line if len(line) <= width else line[:width - 1].rstrip() + "…"


def price_text(offer):
    return "no price yet" if offer.get("price") is None else f"EUR {offer['price']:,.2f}"


def day(text):
    if not text:
        return ""
    d = datetime.datetime.fromisoformat(text)
    return f"{d.day} {d:%b %Y}"


def stamp_text(text):
    d = datetime.datetime.fromisoformat(text)
    return f"{d.day} {d:%b %H:%M}"


def status_text(offer):
    """"Open", "Accepted 17 Dec 2026"."""
    text = STATUS_TEXT.get(offer.get("status"), offer.get("status") or "")
    return f"{text} {day(offer['status_date'])}" if offer.get("status") != "open" and offer.get("status_date") else text


def times_text(offer):
    """"Created 17 Dec 10:12 · changed 18 Dec 09:40"."""
    return f"Created {stamp_text(offer['created'])} · changed {stamp_text(offer['changed'])}"


def matches(offer, text):
    """One search box: number (O12 or 12), company, name, phone (any way written, 4+ digits), email, and both
    text fields."""
    t = text.strip().lower()
    if not t:
        return True
    n = t[1:] if t.startswith("o") and t[1:].isdigit() else t.lstrip("#")
    if n.isdigit() and int(n) == offer["number"]:
        return True
    phone = wo.norm_phone(text)
    if phone and len(re.sub(r"\D", "", text)) >= 4 and offer.get("phone"):
        p = offer["phone"]
        if phone in p or p.endswith(phone.lstrip("+")):
            return True
    return any(t in str(offer.get(k) or "").lower() for k in ("company", "name", "email", "wants", "offered"))


def for_customer(cid):
    return [o for o in list_all() if cid and o.get("customer") == cid]


def open_for_customer(cid):
    return [o for o in for_customer(cid) if o.get("status") == "open"]


def repoint(gone_id, keep_id):
    """Two customers joined: the gone one's offers point to the one kept."""
    for o in for_customer(gone_id):
        o["customer"] = keep_id
        save(o)


# ------------------------------------------------------------------ files

def files(offer):
    try:
        return sorted(p for p in offer["_folder"].iterdir()
                      if p.is_file() and p.name != OFFER_FILE and not p.name.startswith((".", "~")))
    except OSError:
        return []


def drop_problem(path):
    """Why a dropped file can't be kept with an offer, or None: any type, but no folders, empty files or files over
    200 MB (as order drops)."""
    return wo.drop_problem(path, "product")


def add_file(offer, src):
    """Copy one file into the offer's folder (the original stays), through a hidden temp file, then renamed. A name
    already there gets " (2)". Returns the new path."""
    src = Path(src)
    folder = offer["_folder"]
    dest = folder / src.name
    n = 2
    while dest.exists():
        dest = folder / f"{src.stem} ({n}){src.suffix}"
        n += 1
    tmp = folder / f".{src.name}.{uuid.uuid4().hex[:6]}.part"
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    with LOCK:
        save(offer)
    return dest


def remove_file(offer, name):
    """✕: the file goes to the Recycle Bin. Raises OSError with the reason when it can't."""
    import cleanup
    path = offer["_folder"] / name
    if path.is_file():
        why = cleanup.recycle(path)
        if why:
            raise OSError(f"could not move {name} to the Recycle Bin: {why}")
    with LOCK:
        save(offer)
