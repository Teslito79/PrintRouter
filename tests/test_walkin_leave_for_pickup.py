"""2026-12-01_01: "Leave for pickup" (a job already done at the counter: a number, straight to Ready for pickup,
nothing printed) and small / big order numbers (big from #299 down). Temp copy of the folder layout, the test price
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

# ------------------------------------------------------------------ Leave for pickup: 2 document items for Maria
walkin.open_quote_pickup(); pump(0.6)
Q = [x for x in gc.get_objects() if isinstance(x, ws.QuoteScreen) and x.mode == "pickup" and x.win.winfo_exists()][-1]
check("the screen is titled and its main button reads “Leave for pickup”; no drop box, no drop hint",
      Q.win.title().endswith("Leave for pickup") and Q.place_btn.cget("text") == "Leave for pickup"
      and not Q.box.winfo_ismapped() and not any("Drop files" in x for x in texts(Q.win)),
      (Q.win.title(), Q.place_btn.cget("text")))
Q.items = [doc(10, 2), doc(3, 1)]
Q.reprice(); pump(0.2)
check("two A4 documents: ORCA suggests Small", Q.shelf.get() == "small", Q.shelf.get())
Q.cust_vars["name"].set("Maria Georgiou"); Q.cust_vars["phone"].set(""); pump(0.1)
warned = []
messagebox.showwarning = lambda **k: warned.append(k["message"])
Q.place(); pump(0.2)
check("a name and a phone are needed, as in Get Quote", warned == ["Name and phone are both needed."]
      and not wo.used_numbers(), warned)
messagebox.showwarning = lambda **k: None
Q.cust_vars["phone"].set("99 123 456"); pump(0.2)
Q.win.geometry("1320x900+10+10"); pump(0.4)
window_shot.shot(Q.win, OUT / "leave_for_pickup_screen.png")
stock0 = inv.Inventory().get(paper["id"])["stock"]
k = len(SENT)
Q.place(); pump(0.6)
o = get(100)
check("Leave for pickup: #100 (Small), Ready for pickup at once, done by hand",
      o["number"] == 100 and o["status"] == "ready_for_pickup" and o.get("done_by_hand") is True
      and o["shelf"] == "small" and all(i.get("done_by_hand") for i in o["items"]), (o["status"], o.get("shelf")))
check("…the item folders are made (empty), no .cdr, no parts",
      all((o["_folder"] / i["folder"]).is_dir() and not any((o["_folder"] / i["folder"]).iterdir()) for i in o["items"])
      and not o.get("parts"))
dlg = [w for w in Q.win.winfo_children() if isinstance(w, tk.Toplevel) and w.title() == "ORCA - order placed"]
t = texts(dlg[0]) if dlg else []
check("the number window: “Small order:” #100, Ready for pickup",
      "Small order:" in t and "#100" in t and any("Ready for pickup" in x for x in t), t)
for w in dlg:
    w.destroy()
run.update([wo.refresh(x) for x in wo.list_open()]); pump(0.5)
check("no queue entry, no cover sheet, nothing sent",
      100 not in run.plans and not run.waiting_parts(get(100)) and len(SENT) == k
      and not any(100 in b for pid in run.printers for b in run.batches(pid)), (run.plans.get(100), SENT[k:]))
mine = [r for r in log_rows() if r["order"] == "#100"]
check("print_log.csv has its prints once (source walk-in, order #100): 23 A4 B&W sides on 23 sheets",
      len(mine) == 2 and all(r["source"] == "walk-in" for r in mine)
      and sum(int(r["bw sides"]) for r in mine) == 23 and sum(int(r["sheets"]) for r in mine) == 23, mine)
check("…and the paper is taken once (23 sheets)", stock0 - inv.Inventory().get(paper["id"])["stock"] == 23,
      stock0 - inv.Inventory().get(paper["id"])["stock"])
wo._done_bookkeeping(get(100), [0, 1])
check("…a second call writes and takes nothing more", len([r for r in log_rows() if r["order"] == "#100"]) == 2
      and stock0 - inv.Inventory().get(paper["id"])["stock"] == 23)
orders = ws.OrdersScreen(menu, on_back=lambda: None); orders.win.geometry("1300x700+10+10"); pump(1.0)
check("Orders: under Ready for pickup, “Ready for pickup (done at the counter)”",
      any("Ready for pickup (done at the counter)" in x for x in texts(orders.win)), [x for x in texts(orders.win) if "pickup" in x])
orders.win.destroy()

# ------------------------------------------------------------------ adding to it (24_02): a done-by-hand job keeps it Ready
Q.items = [doc(2, 1)]; Q.reprice()
Q.cust_vars["name"].set("Maria Georgiou"); Q.cust_vars["phone"].set("99 123 456"); pump(0.2)
ws.ask_add = lambda parent, candidates, items, rounding, name="": candidates[0]
Q.place(); pump(0.5)
o = get(100)
check("a done-by-hand job added to an order that is Ready for pickup keeps it Ready for pickup",
      len(o["items"]) == 3 and o["status"] == "ready_for_pickup" and o["items"][2].get("done_by_hand"), o["status"])
check("…its prints are logged once too (3 lines for #100)", len([r for r in log_rows() if r["order"] == "#100"]) == 3)
for w in Q.win.winfo_children():
    if isinstance(w, tk.Toplevel):
        w.destroy()
ws.ask_add = lambda *a, **kk: "new"
k_sales = len(wo.read_sales())
due = wo.price_due(o)
wo.finish(o)
sales = wo.read_sales()[k_sales:]
check("Collected writes one sales line with the total", len(sales) == 1 and sales[0]["order"] == "#100"
      and sales[0]["paid"] == f"{due:.2f}", sales)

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
