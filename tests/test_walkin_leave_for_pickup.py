"""2026-12-01_01 / 12-01_02: "Leave for pickup" as a short form (a job made and priced outside ORCA: name, phone or
email, What is it, the price, Small / Big; straight to Ready for pickup, nothing printed or logged) and small / big
order numbers (big from #299 down). Temp copy of the folder layout, the test price
sheet, pretend copiers; pictures of ORCA's own windows only."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests\ (helpers)
import helpers
import csv, ctypes, gc, json, os, shutil, time, tkinter as tk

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
import appicon, theme, driverprint, inventory as inv, jobs, mainmenu, toners, walkin_orders as wo, walkin_prices
import walkin_pricing as P, walkin_screens as ws
from tkinter import messagebox
import window_shot

SENT = helpers.no_printing()
driverprint.option_names = lambda *a: (_ for _ in ()).throw(RuntimeError("no drivers in the test"))
toners.TIMEOUT = 0.2
os.startfile = lambda p: None
ws.ask_keep = lambda parent: True
messagebox.showwarning = lambda **k: None
messagebox.askyesno = lambda *a, **k: True
results = []


def check(name, ok, info=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name, "|", str(info)[:500])


def doc(pages=1, copies=1, size="A4", **kw):
    d = {"kind": "document", "size": size, "pages": pages, "copies": copies, "color": "bw", "color_pages": "",
         "sides": "single", "per_side": 1, "paper": "Normal 80 gsm", "finish": "none", "lam": False, "lam_sheets": 0}
    d.update(kw)
    return d


root = tk.Tk(); root.withdraw(); appicon.apply(root)
menu = mainmenu.MainMenu(root)
menu.toners.timeout = 0.2
run = menu.print_queue
RULES = menu.rules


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


def get(n):
    return wo.load_order(wo.open_dir() / f"#{n}")


def log_rows():
    try:
        return list(csv.DictReader(open(ADMIN / jobs.LOG_FILE, encoding="utf-8-sig")))
    except OSError:
        return []


paper = inv.Inventory().add({"name": "Copy paper A4", "category": "Paper", "stock": 500,
                             "link": {"kind": "paper", "name": "Smooth white 80 gsm", "size": "A4"}})

# ------------------------------------------------------------------ the Walk-in menu
walkin = ws.WalkinScreen(menu, on_back=menu.show_menu)
walkin.win.geometry("1240x760+10+10"); pump(0.6)
b = walkin.buttons["Leave for pickup"]
info = b.grid_info()
cust = walkin.buttons["Customers"].grid_info()
check("the Walk-in menu: “Leave for pickup” in row 3, next to Customers, the same big style",
      int(info["row"]) == 2 and int(cust["row"]) == 2 and int(info["column"]) == int(cust["column"]) + 1
      and b.cget("style") == "Walkin.TButton", (info["row"], info["column"]))
window_shot.shot(walkin.win, OUT / "walkin_menu.png")

# ------------------------------------------------------------------ Leave for pickup: the short form (2026-12-01_02)
def inv_rows():
    try:
        return list(csv.DictReader(open(inv._path(inv.LOG_FILE), encoding="utf-8-sig")))
    except OSError:
        return []


def dialogs(win, title="ORCA - order placed"):
    return [w for w in win.winfo_children() if isinstance(w, tk.Toplevel) and w.title() == title]


log0, inv0, sent0 = len(log_rows()), len(inv_rows()), len(SENT)
walkin.open_quote_pickup(); pump(0.6)
S = [x for x in gc.get_objects() if isinstance(x, ws.PickupScreen) and x.win.winfo_exists()][-1]
t = texts(S.win)
check("Walk-in > Leave for pickup opens the short form, not the item form",
      S.win.title().endswith("Leave for pickup") and not walkin.win.winfo_viewable()
      and not [x for x in gc.get_objects() if isinstance(x, ws.QuoteScreen) and x.win.winfo_exists()]
      and "Add item" not in t and not any("Drop" in x for x in t), t)
check("…its fields top to bottom: Name, Phone, Email, What is it, Price (EUR), Size on the shelf (Small / Big), "
      "Leave for pickup and Cancel",
      all(x in t for x in ("Name", "Phone", "Email", "What is it", "Price (EUR)", "Size on the shelf", "Small", "Big",
                           "Leave for pickup", "Cancel")), t)
check("empty: the button is grey, “Type a name, phone or email”",
      S.place_btn.instate(["disabled"]) and S.reason.cget("text") == "Type a name, phone or email", S.reason.cget("text"))
S.vars["name"].set("Maria"); S.vars["price"].set("abc"); pump(0.1)
check("price “abc”: grey, “Type the price, for example 12.50”",
      S.place_btn.instate(["disabled"]) and S.reason.cget("text") == "Type the price, for example 12.50")
bad = []
for text in ("", "-3", "12,50,1", "1.2.3", "12.505"):
    S.vars["price"].set(text); pump(0.05)
    if not S.place_btn.instate(["disabled"]):
        bad.append(text)
check("…empty, -3, 12,50,1, 1.2.3 and 12.505 keep it grey too", not bad, bad)
check("the price reads comma or point: 12,50 = 12.50, 0 is fine, 7 = 7.00",
      (wo.typed_price("12,50"), wo.typed_price("0"), wo.typed_price("7"), wo.typed_price(" 12.5 ")) == (12.5, 0.0, 7.0, 12.5))
S.vars["price"].set("12,50"); pump(0.1)
check("Maria, 12,50: the button is ready, Small preselected",
      not S.place_btn.instate(["disabled"]) and S.reason.cget("text") == "" and S.shelf.get() == "small"
      and S.shelf_buttons["small"].cget("style") == "Shelf.Print.TButton"
      and S.shelf_buttons["big"].cget("style") == "Shelf.TButton")
S.win.geometry("820x640+10+10"); pump(0.4)
window_shot.shot(S.win, OUT / "leave_for_pickup_form.png")
asked, offered = [], []
ws.ask_keep = lambda parent: asked.append(1) or True
ws.ask_add = lambda *a, **k: offered.append(1) or "new"
S.place_btn.invoke(); pump(0.5)
o = get(100)
it = o["items"][0]
check("name only “Maria”, 12,50, Small: #100, Ready for pickup, one item “Done at the counter”, total 12.50",
      o["number"] == 100 and o["status"] == "ready_for_pickup" and o["shelf"] == "small" and len(o["items"]) == 1
      and it["kind"] == "done_by_hand" and it["description"] == "Done at the counter" and it["price"] == 12.5
      and o["total"] == 12.5 and wo.price_due(o) == 12.5, (o["number"], o["status"], it, o["total"]))
check("…keep_data false, no customer record, no question asked, price typed, no loyalty, no rounding",
      o["keep_data"] is False and o["customer"]["id"].startswith("x") and not wo.Customers().all and not asked
      and not offered and o.get("price_typed") is True and o["loyalty"]["amount"] == 0 and o["rounding"] is None
      and o["changed_total"] is None, (o["customer"], asked, offered))
check("…the order folder is made with order.json only (no item folders, no .cdr)",
      o["_folder"].is_dir() and [p.name for p in o["_folder"].iterdir()] == ["order.json"],
      [p.name for p in o["_folder"].iterdir()])
dlg = dialogs(S.win)
t = texts(dlg[0]) if dlg else []
check("the number window: “Small order:” #100, Ready for pickup, the price",
      "Small order:" in t and "#100" in t and any("Ready for pickup" in x for x in t)
      and any("EUR 12.50" in x for x in t), t)
if dlg:
    dlg[0].geometry("+30+30"); pump(0.4)
    window_shot.shot(dlg[0], OUT / "number_window_small_100.png")
for w in dlg:
    w.destroy()
check("…and the form is empty again, Small", not any(v.get() for v in S.vars.values()) and S.shelf.get() == "small")

known = wo.Customers().resolve("Andreas Ioannou", "+357 99123456", "", "auto")
S.vars["phone"].set("99123456"); pump(0.2)
check("a known phone fills in the name (99123456 = +35799123456)", S.vars["name"].get() == "Andreas Ioannou"
      and "Known customer" in S.known.cget("text"), S.vars["name"].get())
S.vars["what"].set("50 business cards"); S.vars["price"].set("30"); S.set_shelf("big"); pump(0.1)
S.place_btn.invoke(); pump(0.5)
o2 = get(299)
check("phone of a known customer, Big, 30: #299, the customer's order, “50 business cards”, no question",
      o2["shelf"] == "big" and o2["customer"]["id"] == known["id"] and o2["keep_data"] is True
      and o2["items"][0]["description"] == "50 business cards" and o2["total"] == 30 and not asked and not offered,
      (o2["number"], o2["customer"], asked))
dlg = dialogs(S.win)
t = texts(dlg[0]) if dlg else []
check("…its number window: “Big order:” #299", "Big order:" in t and "#299" in t, t)
if dlg:
    dlg[0].geometry("+30+30"); pump(0.4)
    window_shot.shot(dlg[0], OUT / "number_window_pickup_big_299.png")
for w in dlg:
    w.destroy()

ws.ask_keep = lambda parent: asked.append(1) or None
S.vars["phone"].set("99 777 888"); S.vars["price"].set("5"); pump(0.1)
S.place_btn.invoke(); pump(0.3)
check("a new phone asks the first-time question; closing it places nothing",
      asked == [1] and sorted(wo.used_numbers()) == [100, 299] and not dialogs(S.win), sorted(wo.used_numbers()))
ws.ask_keep = lambda parent: asked.append(1) or False
S.place_btn.invoke(); pump(0.3)
o3 = get(101)
check("…Don't keep: #101, keep_data false, no customer record for the phone, phone cleaned (+35799777888)",
      o3["keep_data"] is False and not wo.Customers().by_phone("99777888")
      and wo.norm_phone(o3["customer"]["phone"]) == "+35799777888", o3["customer"])
for w in dialogs(S.win):
    w.destroy()
ws.ask_keep = lambda parent: asked.append(1) or True
S.vars["email"].set("Eleni.K@Example.COM"); S.vars["price"].set("0"); pump(0.1)
S.place_btn.invoke(); pump(0.3)
o4 = get(102)
check("an email only, Keep details: #102, a customer with the email in lowercase, price 0 is fine",
      o4["keep_data"] is True and wo.Customers().by_email("eleni.k@example.com") is not None and o4["total"] == 0,
      o4["customer"])
for w in dialogs(S.win):
    w.destroy()
check("always a new order: the open-order question was never asked, and Get Quote won't offer these orders",
      not offered and wo.open_orders_for("99123456") == [] and wo.open_orders_for("", "eleni.k@example.com") == [])

run.update([wo.refresh(x) for x in wo.list_open()]); pump(0.5)
check("no queue entry, no cover sheet, nothing sent",
      not any(n in run.plans for n in (100, 101, 102, 299)) and len(SENT) == sent0
      and not any(n in b for pid in run.printers for b in run.batches(pid) for n in (100, 101, 102, 299)))
pj = ws.PrintJobsScreen(menu, on_back=lambda: None); pump(0.8)
check("Print Jobs doesn't show them", not any(x.startswith(("#100", "#101", "#102", "#299")) for x in texts(pj.win)))
pj.win.destroy()

orders = ws.OrdersScreen(menu, on_back=lambda: None); orders.win.geometry("1300x900+10+10"); pump(1.0)
t = texts(orders.win)
check("Orders: “Ready for pickup (done at the counter)” for each, the customer, one “Big” tag (#299)",
      sum(1 for x in t if x.startswith("Ready for pickup (done at the counter)")) == 4 and "Maria" in t
      and any(x.startswith("Andreas Ioannou") for x in t) and sum(1 for x in t if x.strip() == "Big") == 1, t)
window_shot.shot(orders.win, OUT / "orders_pickup.png")
check("search finds them by name, phone, email or number",
      wo.matches(get(100), "Maria") and wo.matches(get(299), "99 12 34 56") and wo.matches(get(102), "eleni.k@")
      and wo.matches(get(100), "#100") and not wo.matches(get(299), "Maria"))
orders.details(get(299)); pump(1.0)
D = [x for x in gc.get_objects() if isinstance(x, ws.OrderDetailsScreen) and x.win.winfo_exists()][-1]
t = texts(D.win)
check("Details: What is it and the price, “price typed by staff”",
      any("50 business cards" in x and "EUR 30.00" in x for x in t)
      and any("price typed by staff" in x for x in t), t)
D.back(); pump(0.4)

sales0 = len(wo.read_sales())
orders.collected(get(299)); pump(0.3)
s = wo.read_sales()[sales0:]
check("Collected writes one sales line with the typed price (30.00, “50 business cards”)",
      len(s) == 1 and s[0]["order"] == "#299" and s[0]["paid"] == "30.00" and s[0]["items"] == "50 business cards", s)
check("…the folder moved into the customer's folder, and spending counts the price",
      not (wo.open_dir() / "#299").exists() and wo.spending(known["id"])["all_time"] == 30)
orders.collected(get(100)); pump(0.3)
s = wo.read_sales()[sales0:]
check("Maria's #100 (name only) collected: 12.50 in sales, its folder deleted",
      len(s) == 2 and s[1]["paid"] == "12.50" and not (wo.open_dir() / "#100").exists()
      and not any("#100" in p.name for p in wo.customers_dir().rglob("*") if p.is_dir()), s)
orders.cancel(get(101)); pump(0.3)
check("Cancel order frees the number (#101 is the lowest free small number)", wo.next_number("small") == 100
      and 101 not in wo.used_numbers(), sorted(wo.used_numbers()))
orders.cancel(get(102)); pump(0.3)
check("nothing new in print_log.csv or inventory_log.csv from these orders (left, collected, cancelled)",
      len(log_rows()) == log0 and len(inv_rows()) == inv0, (len(log_rows()) - log0, len(inv_rows()) - inv0))
orders.win.destroy()

# an old 2026-12-01_01 order (whole items, done by hand) still opens, shows and collects
old_items = [doc(2, 1)]
old = wo.place(old_items, P.price_order(walkin_prices.current(), old_items), {"id": "xold01", "name": "Old Style"},
               "quote", None, keep_data=False)
old["status"], old["done_by_hand"] = "ready_for_pickup", True
old["items"][0]["done_by_hand"] = True
old["stock_taken"] = ["done:0"]
wo.save_order(old)
orders = ws.OrdersScreen(menu, on_back=lambda: None); pump(1.0)
check("an old 01 order shows “Ready for pickup (done at the counter)” in Orders",
      any(x.startswith("Ready for pickup (done at the counter)") for x in texts(orders.win)))
orders.details(get(old["number"])); pump(1.0)
D = [x for x in gc.get_objects() if isinstance(x, ws.OrderDetailsScreen) and x.win.winfo_exists()][-1]
check("…its Details show the item as done at the counter (no file wanted)",
      any(x.strip() == "done at the counter" for x in texts(D.win)) and not any("waiting for the file" in x for x in texts(D.win)))
D.back(); pump(0.3)
due = wo.price_due(get(old["number"]))
orders.collected(get(old["number"])); pump(0.3)
s = wo.read_sales()[-1]
check("…and it collects as before (one sales line with its total)", s["order"] == f"#{old['number']}"
      and s["paid"] == f"{due:.2f}" and s["items"] == "Document A4 2 pages x 1", s)
orders.win.destroy()
S.back(); pump(0.3)
check("Back returns to the Walk-in menu", walkin.win.winfo_viewable())
ws.ask_add = lambda *a, **kk: "new"

# ------------------------------------------------------------------ small and big numbers
pl = walkin_prices.current()
c = wo.Customers().resolve("Nikos P.", "99 222 333", "", 0)


def place(items, shelf=None):
    shelf = shelf or wo.suggest_shelf(items, RULES)
    return wo.place(items, P.price_order(pl, items), dict(c, entered_name="Nikos P.", entered_phone="99 222 333"),
                    "quote", None, shelf=shelf)


a, b2 = place([doc()]), place([doc()])
check("small orders get #100, #101", (a["number"], b2["number"]) == (100, 101), (a["number"], b2["number"]))
poster = place([doc(1, 100, size="A3")])
spiral = place([doc(20, 2, finish="spiral")])
nd = ws.NumberDialog(menu.win, poster); nd.dlg.geometry("+30+30"); pump(0.4)
check("the number window for the poster: “Big order:” #299", "Big order:" in texts(nd.dlg) and "#299" in texts(nd.dlg))
window_shot.shot(nd.dlg, OUT / "number_window_big_299.png")
nd.dlg.destroy()
check("an A3 poster order gets #299, then a spiral-bound one #298", (poster["number"], spiral["number"]) == (299, 298)
      and poster["shelf"] == spiral["shelf"] == "big", (poster["number"], spiral["number"]))
check("lamination of 25 sheets is Big, of 10 Small",
      wo.suggest_shelf([doc(5, 5, lam=True, lam_sheets=25)], RULES) == "big"
      and wo.suggest_shelf([doc(5, 2, lam=True, lam_sheets=10)], RULES) == "small")
check("A3 lamination alone counts as A3 (Big)", wo.suggest_shelf([doc(1, 1, lam=True, lam_sheets=2, size="A3")], RULES) == "big")
switched = place([doc(1, 50, size="A3")], shelf="small")
check("staff switching Big to Small gets the low number (#102)", switched["number"] == 102 and switched["shelf"] == "small",
      switched["number"])
wo.finish(get(101), cancelled=True)
check("Cancel frees the number (#101 is next for a small order)", wo.next_number("small") == 101)
check("the rule from rules.json: laminate_sheets_over 5 makes 10 sheets Big",
      wo.suggest_shelf([doc(5, 2, lam=True, lam_sheets=10)], dict(RULES, walkin_big_order={"laminate_sheets_over": 5})) == "big")
check("…and spiral: false lets a spiral job be Small",
      wo.suggest_shelf([doc(20, 2, finish="spiral")], dict(RULES, walkin_big_order={"spiral": False})) == "small")

# the screen: ORCA pre-picks, staff can change it, and the number window says "Big order: #297"
walkin.open_quote("quote"); pump(0.5)
G = [x for x in gc.get_objects() if isinstance(x, ws.QuoteScreen) and x.mode == "quote" and x.win.winfo_exists()][-1]
G.items = [doc(1, 30, size="A3")]; G.reprice(); pump(0.2)
check("Get Quote: an A3 item pre-picks Big", G.shelf.get() == "big", G.shelf.get())
G.shelf.set("small"); G.reprice(); pump(0.1)
check("…staff can change it (it stays until the items change)", G.shelf.get() == "small")
G.items = [doc(1, 30, size="A3"), doc(1, 1, size="A3")]; G.reprice(); pump(0.1)
check("…the items change: ORCA suggests again", G.shelf.get() == "big")
G.cust_vars["name"].set("Eleni K."); G.cust_vars["phone"].set("99 444 555"); pump(0.2)
G.place(); pump(0.6)
dlg = [w for w in G.win.winfo_children() if isinstance(w, tk.Toplevel) and w.title() == "ORCA - order placed"]
t = texts(dlg[0]) if dlg else []
check("the number window: “Big order:” #297", "Big order:" in t and "#297" in t, t)
if dlg:
    dlg[0].geometry("+30+30"); pump(0.4)
    window_shot.shot(dlg[0], OUT / "number_window_big.png")
    dlg[0].destroy()
orders = ws.OrdersScreen(menu, on_back=lambda: None); orders.win.geometry("1300x900+10+10"); pump(1.0)
check("Orders shows a “Big” tag on the three big orders (#299, #298, #297)",
      sum(1 for x in texts(orders.win) if x.strip() == "Big") == 3
      and all(str(w.cget("background")).lower() == theme.WARN.lower() for w in all_w(orders.win)
              if isinstance(w, tk.Label) and w.cget("text").strip() == "Big"),
      [x for x in texts(orders.win) if x.strip() == "Big"])
window_shot.shot(orders.win, OUT / "orders_big_tag.png")
orders.win.destroy()

# adding an A3 item to a small order keeps its number and says it is now big
small = place([doc(2, 1)])
o = wo.add_items(get(small["number"]), [doc(1, 10, size="A3")])
check("a small order that gets an A3 item keeps its number, and is now big",
      o["number"] == small["number"] and o["shelf"] == "big" and o["added"][-1]["now_big"], (o["number"], o["shelf"]))
nd = ws.NumberDialog(menu.win, o, [len(o["items"]) - 1]); pump(0.3)
check("…the number window says “This order is now big: move it to the big shelf”",
      any("This order is now big: move it to the big shelf" in x for x in texts(nd.dlg)), texts(nd.dlg))
nd.dlg.destroy()

# the ranges meet: with #100-#298 taken, a small order gets #299
wo.finish(get(299), cancelled=True)  # #299 free again
for n in range(100, 299):
    (wo.open_dir() / f"#{n}").mkdir(exist_ok=True)
check("with #100-#298 taken, a small order gets #299", wo.next_number("small") == 299 and wo.next_number("big") == 299,
      (wo.next_number("small"), wo.next_number("big")))

root.destroy()
print(f"{sum(results)}/{len(results)} passed")
