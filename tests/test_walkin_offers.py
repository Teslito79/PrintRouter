"""2026-12-17_01: Offers in Walk-in (a written record: the customer typed or picked, what they want, what we offered,
a typed price, the design or sample files; no pricing, no printing). Temp copy of the folder layout; the Recycle Bin
is a pretend one; pictures of ORCA's own windows only."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests\ (helpers)
import helpers
import ctypes, gc, json, os, shutil, time, tkinter as tk

ctypes.windll.shcore.SetProcessDpiAwareness(1)
APP = helpers.APP
TMP, OUT = helpers.dirs(__file__)
ADMIN = TMP / "ORCA" / "ADMIN"
ADMIN.mkdir(parents=True)
for f in ("prices.json", "icon.ico"):
    shutil.copyfile(APP / f, ADMIN / f)
import price_sheet as ps
ps.test_sheet(helpers.PRICE_TEMPLATE, ADMIN / "Walk-in_Prices.xlsx")
rules = json.loads((APP / "rules.json").read_text(encoding="utf-8"))
for d in ("pending", "orders", "finished"):
    (ADMIN / d).mkdir()
rules.update(pending_folder=str(ADMIN / "pending"), orders_folder=str(ADMIN / "orders"),
             finished_folder=str(ADMIN / "finished"), templates_folder=str(APP / "templates"))
(ADMIN / "rules.json").write_text(json.dumps(rules), encoding="utf-8")
helpers.use_temp_admin(ADMIN)
import appicon, cleanup, driverprint, inventory as inv, jobs, mainmenu, offers, offers_screens as osc, toners
import walkin_orders as wo, walkin_screens as ws
from tkinter import messagebox
import window_shot

SENT = helpers.no_printing()
driverprint.option_names = lambda *a: (_ for _ in ()).throw(RuntimeError("no drivers in the test"))
toners.TIMEOUT = 0.2
started = []
os.startfile = lambda p: started.append(str(p))
recycled = []
BIN = TMP / "pretend recycle bin"
BIN.mkdir()


def pretend_recycle(path):
    recycled.append(Path(path).name)
    shutil.move(str(path), str(BIN / Path(path).name))
    return None


cleanup.recycle = pretend_recycle
asked_keep = []
keep_answer = {"value": True}
ws.ask_keep = lambda parent: asked_keep.append(1) or keep_answer["value"]
warned, questions = [], []
messagebox.showwarning = lambda **k: warned.append(k["message"])
messagebox.showinfo = lambda **k: warned.append(k["message"])
yes = {"value": True}
messagebox.askyesno = lambda **k: questions.append(k["message"]) or yes["value"]
results = []


def check(name, ok, info=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name, "|", str(info)[:500])


root = tk.Tk(); root.withdraw(); appicon.apply(root)
menu = mainmenu.MainMenu(root)
menu.toners.timeout = 0.2


def pump(secs=0.4):
    end = time.time() + secs
    while time.time() < end:
        root.update(); time.sleep(0.03)


def texts(w):
    out = []
    for x in [w] + all_w(w):
        try:
            t = x.cget("text")
        except tk.TclError:
            continue
        if t:
            out.append(str(t))
    return out


def all_w(w):
    return [c for ch in w.winfo_children() for c in [ch] + all_w(ch)]


def live(cls):
    return [x for x in gc.get_objects() if isinstance(x, cls) and x.win.winfo_exists()]


def form():
    return live(osc.OfferForm)[-1]


def until_closed(F, secs=10):
    end = time.time() + secs
    while F.win.winfo_exists() and time.time() < end:
        pump(0.1)
    return not F.win.winfo_exists()


def fill(F, **v):
    for k in ("company", "name", "phone", "email", "price"):
        if k in v:
            F.vars[k].set(v[k])
    for k in ("wants", "offered"):
        if k in v:
            F.texts[k].delete("1.0", "end")
            F.texts[k].insert("1.0", v[k])
    F.check(); pump(0.1)


# the customer's files, as they would come from Downloads or a USB stick
SRC = TMP / "from the customer"
SRC.mkdir()
pdf = SRC / "Alpha brochure.pdf"
pdf.write_bytes(b"%PDF-1.4\n% pretend design\n" * 50)
jpg = SRC / "sample photo.jpg"
jpg.write_bytes(b"\xff\xd8\xff" + b"0" * 4000)
empty = SRC / "empty.pdf"
empty.write_bytes(b"")
folder = SRC / "a folder"
folder.mkdir()
log_files = [ADMIN / jobs.LOG_FILE, inv._path(inv.LOG_FILE), wo.sales_path()]
before_logs = [p.exists() for p in log_files]

# ------------------------------------------------------------------ the menu
walkin = ws.WalkinScreen(menu, on_back=menu.show_menu)
walkin.win.geometry("1240x760+10+10"); pump(0.6)
b = walkin.buttons["Offers"]
lp = walkin.buttons["Leave for pickup"].grid_info()
check("Walk-in shows Offers in row 3 after Leave for pickup, in the same big style",
      int(b.grid_info()["row"]) == 2 and int(b.grid_info()["column"]) == int(lp["column"]) + 1
      and b.cget("style") == "Walkin.TButton" and any("Offers: offers for big orders and companies" in x
                                                      for x in texts(walkin.win)), b.grid_info())
window_shot.shot(walkin.win, OUT / "walkin_menu.png")
b.invoke(); pump(0.6)
L = live(osc.OffersScreen)[-1]
check("…it opens the Offers list (the Walk-in menu hides), empty: “0 open offers”",
      not walkin.win.winfo_viewable() and L.footer.cget("text") == "0 open offers" and not L.tree.get_children()
      and L.filter.get() == "open")

# ------------------------------------------------------------------ first new offer: Alpha Ltd
L.buttons["New offer"].invoke(); pump(0.6)
F = form()
check("New offer opens the form; empty, Save is grey: “Type a company, name, phone or email (or pick a customer)”",
      not L.win.winfo_viewable() and F.save_btn.instate(["disabled"])
      and F.reason.cget("text") == "Type a company, name, phone or email (or pick a customer)", F.reason.cget("text"))
t = texts(F.win)
check("…the form has Pick a customer…, Company, Name, Phone, Email, What they want, What we offered, Price, Status, "
      "the drop box and Choose file…, Save and Cancel, and no print button",
      all(x in t for x in ("Pick a customer…", "Company", "Name", "Phone", "Email", "What they want", "What we offered",
                           "Price (EUR)", "Open", "Accepted", "Declined", osc.DROP_TEXT, "Choose file…", "Save",
                           "Cancel")) and not any("Print" in x for x in t), t)
fill(F, company="Alpha Ltd")
check("…a company but nothing wanted: “Write what they want”", F.reason.cget("text") == "Write what they want")
fill(F, wants="500 brochures A4, 8 pages, colour\nDelivered by January", price="abc")
check("…price “abc”: “Type the price, for example 450.00, or leave it empty”",
      F.save_btn.instate(["disabled"]) and F.reason.cget("text").startswith("Type the price"))
bad = []
for text in ("-1", "12.505", "1,2,3"):
    fill(F, price=text)
    if not F.save_btn.instate(["disabled"]):
        bad.append(text)
check("…-1, 12.505 and 1,2,3 keep it grey too", not bad, bad)
fill(F, phone="22123456", offered="Offset print on silk 150 gsm, folded, 2 weeks", price="450,00")
check("…filled in: Save is ready", not F.save_btn.instate(["disabled"]) and F.reason.cget("text") == "")
F.dropped([str(pdf)]); pump(0.1)
chosen = []
ws.choose_files = lambda parent, many, title="Choose file", types=None: chosen.append(many) or [str(jpg)]
[x for x in all_w(F.win) if isinstance(x, tk.Widget) and x.winfo_class() == "TButton"
 and x.cget("text") == "Choose file…"][0].invoke(); pump(0.2)
check("a dropped PDF and a JPG from Choose file… (the file window takes several) are listed, copied in at Save",
      chosen == [True] and [Path(p).name for p in F.pending] == ["Alpha brochure.pdf", "sample photo.jpg"]
      and any("copied in at Save" in x for x in texts(F.win)) and not offers.offers_dir().exists(), F.pending)
F.win.geometry("1000x880+10+10"); pump(0.4)
window_shot.shot(F.win, OUT / "new_offer_form.png")
F.save_btn.invoke()
check("Save closes the form once the files are copied", until_closed(F))
pump(0.4)
o1 = offers.get(1)
alpha = wo.Customers().lookup("22123456", "")
check("the first-time question at the first Save; Keep details gives O1 with a customer record",
      asked_keep == [1] and alpha is not None and o1["customer"] == alpha["id"] and alpha["name"] == "Alpha Ltd",
      (asked_keep, o1.get("customer"), alpha and alpha["name"]))
check("…offer.json: number 1, Open, Alpha Ltd, phone +35722123456, the texts, price 450.0, created = changed",
      o1["number"] == 1 and o1["status"] == "open" and o1["company"] == "Alpha Ltd" and o1["phone"] == "+35722123456"
      and o1["wants"].startswith("500 brochures") and o1["offered"].startswith("Offset print") and o1["price"] == 450.0
      and o1["created"] == o1["changed"] and o1["status_date"] is None
      and set(o1) >= {"number", "created", "changed", "status", "status_date", "customer", "company", "name", "phone",
                      "email", "wants", "offered", "price", "files"}, o1)
names = sorted(p.name for p in (offers.offers_dir() / "O1").iterdir())
check("…the folder Walk-in\\Offers\\O1 next to Walk-in\\Open holds offer.json, the PDF and the JPG; the originals stay",
      offers.offers_dir() == wo.base_dir() / "Offers" and names == ["Alpha brochure.pdf", "offer.json", "sample photo.jpg"]
      and o1["files"] == ["Alpha brochure.pdf", "sample photo.jpg"] and pdf.exists() and jpg.exists()
      and (offers.offers_dir() / "O1" / "Alpha brochure.pdf").read_bytes() == pdf.read_bytes(), names)
check("…back on the list: O1, Alpha Ltd, EUR 450.00, Open; “1 open offer”",
      L.win.winfo_viewable() and L.tree.item("1")["values"][0] == "O1" and L.tree.item("1")["values"][2] == "Alpha Ltd"
      and L.tree.item("1")["values"][4] == "EUR 450.00" and L.tree.item("1")["values"][5] == "Open"
      and L.footer.cget("text") == "1 open offer", L.tree.item("1")["values"])

# ------------------------------------------------------------------ the second offer: a picked customer
maria = wo.Customers().resolve("Maria Georgiou", "99 123 456", "maria@example.com", "auto")
L.buttons["New offer"].invoke(); pump(0.5)
F = form()
P = osc.CustomerPicker(F.win); pump(0.3)
P.search.set("maria"); pump(0.1)
check("Pick a customer…: a search over the customers (name, phone, email)",
      list(P.tree.get_children()) == [maria["id"]] and P.tree.item(maria["id"])["values"][0] == "Maria Georgiou")
P.search.set("99 12"); pump(0.1)
found_by_phone = list(P.tree.get_children())
P.tree.selection_set(maria["id"]); P.pick(); pump(0.1)
check("…by phone too, and Pick gives the customer", found_by_phone == [maria["id"]] and P.result["id"] == maria["id"])
osc.pick_customer = lambda parent: wo.Customers().all[maria["id"]]
[x for x in all_w(F.win) if x.winfo_class() == "TButton" and x.cget("text") == "Pick a customer…"][0].invoke(); pump(0.2)
check("…picking fills in name, phone and email and says “Known customer: Maria Georgiou …”",
      (F.vars["name"].get(), F.vars["phone"].get(), F.vars["email"].get())
      == ("Maria Georgiou", "+35799123456", "maria@example.com") and F.known.cget("text").startswith(
          "Known customer: Maria Georgiou"), F.known.cget("text"))
fill(F, wants="Calendars 2027, 200 pieces")
F.save_btn.invoke(); until_closed(F); pump(0.3)
o2 = offers.get(2)
check("the second offer: O2 for Maria (linked), no price, no question", o2["customer"] == maria["id"]
      and o2["price"] is None and asked_keep == [1] and L.tree.item("2")["values"][4] == "no price yet",
      (o2["customer"], L.tree.item("2")["values"]))

# ------------------------------------------------------------------ a name only; Don't keep; the question closed
count = len(wo.Customers().all)
L.buttons["New offer"].invoke(); pump(0.5)
F = form()
fill(F, name="Kostas", wants="A banner, 2 m")
F.save_btn.invoke(); until_closed(F); pump(0.3)
o3 = offers.get(3)
check("a name only: O3, no question, no customer record", asked_keep == [1] and o3["customer"] is None
      and len(wo.Customers().all) == count and o3["name"] == "Kostas")
L.buttons["New offer"].invoke(); pump(0.5)
F = form()
fill(F, name="Petros", phone="99 555 666", wants="Stickers")
keep_answer["value"] = None
F.save_btn.invoke(); pump(0.3)
check("a new phone, the first-time question closed: nothing is saved, the form stays",
      asked_keep == [1, 1] and offers.next_number() == 4 and F.win.winfo_exists())
keep_answer["value"] = False
F.save_btn.invoke(); until_closed(F); pump(0.3)
o4 = offers.get(4)
check("…Don't keep: O4 keeps the contact details in offer.json only (no customer record)",
      o4["customer"] is None and o4["phone"] == "+35799555666" and o4.get("dont_keep") is True
      and wo.Customers().lookup("99555666", "") is None and len(wo.Customers().all) == count)
keep_answer["value"] = True
L.tree.selection_set("4"); L.open_selected(); pump(0.5)
F = form()
fill(F, offered="Vinyl stickers, 100 pieces")
F.save_btn.invoke(); until_closed(F); pump(0.3)
check("…saving O4 again doesn't ask again", asked_keep == [1, 1, 1] and offers.get(4)["customer"] is None)

# ------------------------------------------------------------------ Cancel
L.buttons["New offer"].invoke(); pump(0.5)
F = form()
q = len(questions)
F.cancel(); pump(0.3)
check("Cancel on an untouched form asks nothing and closes", len(questions) == q and not F.win.winfo_exists())
L.buttons["New offer"].invoke(); pump(0.5)
F = form()
fill(F, name="Someone")
F.dropped([str(pdf)])
yes["value"] = False
F.cancel(); pump(0.2)
check("…with something typed it asks (No keeps the form)", len(questions) == q + 1 and F.win.winfo_exists())
yes["value"] = True
F.cancel(); pump(0.3)
check("…Yes: nothing saved, nothing copied", not F.win.winfo_exists() and offers.next_number() == 5)

# ------------------------------------------------------------------ status, filter, search
L.tree.selection_set("1")
q = len(questions)
L.accepted(); pump(0.2)
o1 = offers.get(1)
check("Accepted on O1 asks once; only the status changes, with the date",
      len(questions) == q + 1 and "O1" in questions[-1] and o1["status"] == "accepted" and o1["status_date"]
      and o1["price"] == 450.0 and o1["offered"].startswith("Offset"), questions[-1:])
check("…O1 leaves the Open filter (“3 open offers”)", not L.tree.exists("1") and L.footer.cget("text") == "3 open offers")
L.filter_buttons["all"].invoke(); pump(0.1)
check("…shows under All with the date (“Accepted 17 Dec 2026”)", L.tree.exists("1")
      and L.tree.item("1")["values"][5] == offers.status_text(o1) and str(L.tree.item("1")["values"][5]).startswith(
          "Accepted "), L.tree.item("1")["values"])
L.filter_buttons["accepted"].invoke(); pump(0.1)
check("…and under Accepted, alone", list(L.tree.get_children()) == ["1"])
L.filter_buttons["open"].invoke(); pump(0.1)
L.tree.selection_set("4"); L.declined(); pump(0.1)
L.filter_buttons["declined"].invoke(); pump(0.1)
check("Declined works the same way", list(L.tree.get_children()) == ["4"] and offers.get(4)["status"] == "declined")
L.filter_buttons["all"].invoke(); pump(0.1)
check("All, newest first by default: O4, O3, O2, O1", list(L.tree.get_children()) == ["4", "3", "2", "1"])
L.sort("price"); pump(0.1)
check("sort by price (highest first; no price last)", list(L.tree.get_children())[0] == "1")
L.sort("who"); pump(0.1)
check("sort by customer (A-Z)", [L.tree.item(i)["values"][2] for i in L.tree.get_children()]
      == ["Alpha Ltd", "Kostas", "Maria Georgiou", "Petros"], [L.tree.item(i)["values"][2] for i in L.tree.get_children()])
L.sort("number"); pump(0.1)
found = {}
for text in ("alpha", "22123456", "22 12 34 56", "silk", "O1", "maria@example", "calendars", "Kostas"):
    L.search.set(text); pump(0.05)
    found[text] = list(L.tree.get_children())
L.search.set("")
check("search: “alpha”, “22123456” and a word of the offered text (“silk”) each find O1",
      found["alpha"] == ["1"] and found["22123456"] == ["1"] and found["22 12 34 56"] == ["1"] and found["silk"] == ["1"]
      and found["O1"] == ["1"], found)
check("…and the email, what they want and a name find theirs", found["maria@example"] == ["2"]
      and found["calendars"] == ["2"] and found["Kostas"] == ["3"], found)
L.tree.selection_set("1"); L.open_folder()
check("Open folder opens the offer's folder", started[-1:] == [str(offers.offers_dir() / "O1")], started[-1:])
L.win.geometry("1200x760+10+10"); pump(0.4)
window_shot.shot(L.win, OUT / "offers_list.png")

# ------------------------------------------------------------------ back to Open, files on a saved offer
L.tree.selection_set("1"); L.open_selected(); pump(0.6)
F = form()
t = texts(F.win)
check("Open… O1: its fields, its two files with Open and ✕, “Created … · changed …”",
      F.vars["company"].get() == "Alpha Ltd" and F.vars["price"].get() == "450.00" and F.status.get() == "accepted"
      and any("Alpha brochure.pdf" in x for x in t) and any("sample photo.jpg" in x for x in t)
      and t.count("✕") == 2 and any(x.startswith("Created ") and " · changed " in x for x in t), F.times.cget("text"))
F.win.geometry("1000x880+10+10"); pump(0.4)
window_shot.shot(F.win, OUT / "offer_form_with_files.png")
[x for x in all_w(F.win) if x.winfo_class() == "TButton" and x.cget("text") == "Open"][0].invoke()
check("…Open opens a file with its own program", started[-1].endswith("Alpha brochure.pdf"), started[-1:])
w = len(warned)
F.dropped([str(folder), str(empty)]); pump(0.2)
check("a folder or an empty file dropped is refused with a message, nothing copied",
      len(warned) == w + 1 and "is a folder" in warned[-1] and "is empty" in warned[-1]
      and len(offers.files(offers.get(1))) == 2, warned[-1:])
note = SRC / "notes.txt"
note.write_text("call back on Monday", encoding="utf-8")
F.dropped([str(note)])
end = time.time() + 5
while time.time() < end and len(offers.files(offers.get(1))) < 3:
    pump(0.1)
pump(0.3)
check("a file dropped on a saved offer is copied in at once (any type)",
      [p.name for p in offers.files(offers.get(1))] == ["Alpha brochure.pdf", "notes.txt", "sample photo.jpg"]
      and offers.get(1)["files"] == ["Alpha brochure.pdf", "notes.txt", "sample photo.jpg"])
q = len(questions)
F.remove_file("notes.txt", offers.offers_dir() / "O1" / "notes.txt", False); pump(0.2)
check("✕ asks, then the file goes to the Recycle Bin", len(questions) == q + 1 and recycled == ["notes.txt"]
      and not (offers.offers_dir() / "O1" / "notes.txt").exists() and (BIN / "notes.txt").exists()
      and offers.get(1)["files"] == ["Alpha brochure.pdf", "sample photo.jpg"])
changed_before = offers.get(1)["changed"]
time.sleep(1.1)
F.status_buttons["open"].invoke(); pump(0.1)
F.save_btn.invoke(); until_closed(F); pump(0.3)
o1 = offers.get(1)
check("setting O1 back to Open in its form and saving works (no date, changed moved on)",
      o1["status"] == "open" and o1["status_date"] is None and o1["changed"] > changed_before
      and o1["created"] < o1["changed"] and asked_keep == [1, 1, 1])

# ------------------------------------------------------------------ Customers
L.back(); pump(0.4)
C = ws.CustomersScreen(menu, on_back=lambda: None); pump(0.6)
C.tree.selection_set(maria["id"]); pump(0.3)
rows = {i: C.orders.item(i)["values"] for i in C.orders.get_children()}
check("Customers: Maria's list shows “Offer O2 · Open · no price yet”",
      "offer:2" in rows and rows["offer:2"][2] == "Offer O2 · Open · no price yet", rows)
C.tree.selection_set(alpha["id"]); pump(0.3)
rows = {i: C.orders.item(i)["values"] for i in C.orders.get_children()}
check("…Alpha's shows “Offer O1 · Open · EUR 450.00”", rows.get("offer:1", [0, 0, ""])[2] == "Offer O1 · Open · EUR 450.00",
      rows)
C.tree.selection_set(maria["id"]); pump(0.2)
C.orders.selection_set("offer:2"); C.open_offer(); pump(0.5)
F = form()
check("…Open… goes to the offer form", F.offer["number"] == 2 and not C.win.winfo_viewable())
F.cancel(); pump(0.4)
check("…and back to Customers", C.win.winfo_viewable())
w = len(warned)
C.forget(); pump(0.2)
check("Forget customer… is refused while O2 is open, naming it", len(warned) == w + 1 and "O2" in warned[-1]
      and maria["id"] in wo.Customers().all, warned[-1:])
C.win.destroy()

# ------------------------------------------------------------------ nothing else moves
check("no print_log.csv, inventory or sales_log.csv lines from offers; nothing printed",
      [p.exists() for p in log_files] == before_logs == [False, False, False] and not SENT, [p.exists() for p in log_files])
check("offers never count toward spending", wo.spending(maria["id"])["all_time"] == 0
      and wo.spending(alpha["id"])["orders"] == 0)
check("numbers are never reused (the next is O5); offers are never deleted (no delete button)",
      offers.next_number() == 5 and sorted(offers.folder_number(d.name) for d in offers.offers_dir().iterdir())
      == [1, 2, 3, 4] and "Delete" not in L.buttons and "Remove" not in L.buttons)

root.destroy()
print(f"{sum(results)}/{len(results)} passed")
