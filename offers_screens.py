"""The Offers screens (2026-12-17_01): the list (Walk-in > Offers) and the offer form. Data in offers.py.
Everything is typed by staff: no price list, no pricing, no printing."""
import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import filedrop
import offers
import theme
import walkin_orders as wo
import walkin_screens as ws

FONT = ws.FONT
DROP_TEXT = "⤓  Drop the customer's design or sample here"


def open_file(parent, path):
    try:
        os.startfile(path)
    except OSError as e:
        messagebox.showwarning(parent=parent, title="ORCA", message=f"Could not open {Path(path).name}.\n\n{e}")


# ------------------------------------------------------------------ the list

class OffersScreen(ws.Screen):
    """Number, date, customer, what they want, price, status; sort by any column (newest first), one search box,
    Open / Accepted / Declined / All. New offer, Open… (or a double-click), Open folder, Accepted, Declined. Offers
    are never deleted."""

    COLUMNS = (("number", "#", 70), ("date", "Date", 120), ("who", "Customer", 220), ("wants", "What they want", 380),
               ("price", "Price", 120), ("status", "Status", 170))
    FILTERS = (("open", "Open"), ("accepted", "Accepted"), ("declined", "Declined"), ("all", "All"))

    def __init__(self, ctx, on_back):
        super().__init__(ctx, "Offers", on_back, size="1200x760")
        f = self.frame
        f.rowconfigure(3, weight=1)
        ttk.Label(self.top, text="Search:").pack(side="left", padx=(40, 6))
        self.search = tk.StringVar()
        ttk.Entry(self.top, textvariable=self.search, width=28, font=FONT).pack(side="left")
        self.search.trace_add("write", lambda *_: self.fill())
        ttk.Label(self.top, text="number, company, name, phone, email or any word", style="Small.TLabel").pack(
            side="left", padx=8)
        bar = ttk.Frame(f)
        bar.grid(row=2, column=0, sticky="w", pady=(10, 6))
        ttk.Label(bar, text="Show:").pack(side="left", padx=(0, 8))
        self.filter = tk.StringVar(value="open")
        self.filter_buttons = {}
        for value, text in self.FILTERS:
            b = ttk.Radiobutton(bar, text=text, value=value, variable=self.filter, command=self.fill)
            b.pack(side="left", padx=(0, 12))
            self.filter_buttons[value] = b
        self.tree = ttk.Treeview(f, columns=[c[0] for c in self.COLUMNS], show="headings", selectmode="browse")
        for key, text, width in self.COLUMNS:
            self.tree.heading(key, text=text, anchor="w", command=lambda k=key: self.sort(k))
            self.tree.column(key, width=width, anchor="e" if key == "price" else "w", stretch=key in ("who", "wants"))
        self.tree.grid(row=3, column=0, sticky="nsew")
        self.tree.bind("<Double-Button-1>", lambda _e: self.open_selected())
        buttons = ttk.Frame(f)
        buttons.grid(row=4, column=0, sticky="we", pady=(10, 0))
        self.buttons = {}
        for text, command, style in (("New offer", self.new_offer, "Print.TButton"), ("Open…", self.open_selected, None),
                                     ("Open folder", self.open_folder, None), ("Accepted", self.accepted, None),
                                     ("Declined", self.declined, None)):
            b = ttk.Button(buttons, text=text, command=command, style=style or "TButton")
            b.pack(side="left", padx=(0, 8))
            self.buttons[text] = b
        self.footer = ttk.Label(buttons, text="", style="Head.TLabel")
        self.footer.pack(side="right")
        self.sort_by, self.descending = "number", True
        self.refresh()
        self.ready()

    def refresh(self):
        self.all = offers.list_all()
        self.fill()

    def sort(self, key):
        if self.sort_by == key:
            self.descending = not self.descending
        else:
            self.sort_by, self.descending = key, key in ("number", "date", "price")
        self.fill()

    def sort_key(self, o):
        key = self.sort_by
        if key in ("number", "date"):
            return o["number"]
        if key == "price":
            return -1 if o.get("price") is None else o["price"]
        if key == "who":
            return offers.who(o).lower()
        if key == "wants":
            return offers.first_line(o.get("wants")).lower()
        return (o.get("status") or "", o.get("status_date") or "")

    def shown(self):
        which, text = self.filter.get(), self.search.get()
        return [o for o in self.all if (which == "all" or o.get("status") == which) and offers.matches(o, text)]

    def fill(self):
        keep = self.selected_number()
        self.tree.delete(*self.tree.get_children())
        rows = sorted(self.shown(), key=self.sort_key, reverse=self.descending)
        for o in rows:
            self.tree.insert("", "end", iid=str(o["number"]), values=(
                offers.number_text(o), offers.day(o["created"]), offers.who(o), offers.first_line(o.get("wants")),
                offers.price_text(o), offers.status_text(o)))
        for k, text, _ in self.COLUMNS:
            arrow = (" ▼" if self.descending else " ▲") if k == self.sort_by else ""
            self.tree.heading(k, text=text + arrow)
        n = sum(1 for o in self.all if o.get("status") == "open")
        self.footer.config(text=f"{n} open offer{'' if n == 1 else 's'}")
        if keep and self.tree.exists(str(keep)):
            self.tree.selection_set(str(keep))

    def selected_number(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def need(self):
        n = self.selected_number()
        if n is None:
            messagebox.showinfo(parent=self.win, title="ORCA", message="Select an offer first.")
            return None
        try:
            return offers.get(n)
        except (OSError, ValueError):
            messagebox.showwarning(parent=self.win, title="ORCA", message=f"O{n} can't be read.")
            return None

    def back_here(self):
        self.refresh()
        self.show()

    def new_offer(self):
        self.win.withdraw()
        OfferForm(self.ctx, None, on_back=self.back_here)

    def open_selected(self):
        offer = self.need()
        if offer:
            self.win.withdraw()
            OfferForm(self.ctx, offer, on_back=self.back_here)

    def open_folder(self):
        offer = self.need()
        if offer:
            open_file(self.win, offer["_folder"])

    def set_status(self, status):
        offer = self.need()
        if not offer:
            return
        word = offers.STATUS_TEXT[status].lower()
        if offer.get("status") == status:
            messagebox.showinfo(parent=self.win, title="ORCA", message=f"{offers.number_text(offer)} is already {word}.")
            return
        if not messagebox.askyesno(parent=self.win, title="ORCA",
                                   message=f"Mark offer {offers.number_text(offer)} ({offers.who(offer)}) as {word}?"):
            return
        offers.set_status(offer, status)
        self.refresh()

    def accepted(self):
        self.set_status("accepted")

    def declined(self):
        self.set_status("declined")


# ------------------------------------------------------------------ picking a customer

class CustomerPicker:
    """Pick a customer…: a small search over walkin_customers.json (name, phone, email, as on the Customers
    screen). result: the customer record or None."""

    def __init__(self, parent):
        self.result = None
        self.customers = wo.Customers()
        self.dlg = dlg = tk.Toplevel(parent)
        dlg.title("ORCA - pick a customer")
        dlg.transient(parent)
        f = ttk.Frame(dlg, padding=18)
        f.grid(sticky="nsew")
        dlg.columnconfigure(0, weight=1)
        dlg.rowconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(1, weight=1)
        ttk.Label(f, text="Search:").grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.search = tk.StringVar()
        entry = ttk.Entry(f, textvariable=self.search, width=34, font=FONT)
        entry.grid(row=0, column=1, sticky="w")
        self.search.trace_add("write", lambda *_: self.fill())
        self.tree = ttk.Treeview(f, columns=("name", "phones", "emails"), show="headings", height=10,
                                 selectmode="browse")
        for key, text, width in (("name", "Name", 200), ("phones", "Phone(s)", 160), ("emails", "Email(s)", 220)):
            self.tree.heading(key, text=text, anchor="w")
            self.tree.column(key, width=width, anchor="w")
        self.tree.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        self.tree.bind("<Double-Button-1>", lambda _e: self.pick())
        b = ttk.Frame(f)
        b.grid(row=2, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(b, text="Cancel", command=dlg.destroy).pack(side="left", padx=(0, 8))
        self.pick_btn = ttk.Button(b, text="Pick", style="Print.TButton", command=self.pick)
        self.pick_btn.pack(side="left")
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        self.fill()
        theme.dark_title_bar(dlg)
        entry.focus_set()

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        rows = [c for c in self.customers.all.values() if wo.customer_matches(c, self.search.get())]
        for c in sorted(rows, key=lambda c: (c.get("name") or c["folder"]).lower()):
            self.tree.insert("", "end", iid=c["id"], values=(c.get("name") or c["folder"], ", ".join(c.get("phones", [])),
                                                              ", ".join(c.get("emails", []))))

    def pick(self):
        sel = self.tree.selection()
        if sel:
            self.result = self.customers.all.get(sel[0])
            self.dlg.destroy()

    def wait(self):
        self.dlg.grab_set()
        self.dlg.wait_window()
        return self.result


def pick_customer(parent):
    return CustomerPicker(parent).wait()


# ------------------------------------------------------------------ the form

class OfferForm(ws.Screen):
    """New offer / Open…: the customer (picked or typed), what they want, what we offered, the price (may stay
    empty), the status, the design or sample files (a drop box and Choose file…), Save / Cancel. No printing."""

    def __init__(self, ctx, offer, on_back):
        self.offer = offer
        title = f"Offer {offers.number_text(offer)}" if offer else "New offer"
        super().__init__(ctx, title, on_back, size="1000x880")
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        self.back_btn.configure(command=self.cancel)
        f = self.frame
        f.rowconfigure(2, weight=1)
        self.scroll = ws.FormScroll(f)
        self.scroll.canvas.configure(background=theme.BG)
        self.scroll.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        body = self.scroll.inner
        self.pending = []  # a new offer's files, copied in at Save
        self.picked = offer.get("customer") if offer else None
        self.linked = None
        self.vars = {k: tk.StringVar() for k in ("company", "name", "phone", "email", "price")}
        self.status = tk.StringVar(value="open")

        cust = ttk.LabelFrame(body, text="Customer", padding=12, style="Section.TLabelframe")
        cust.grid(row=0, column=0, sticky="we")
        top = ttk.Frame(cust)
        top.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))
        ttk.Button(top, text="Pick a customer…", command=self.pick).pack(side="left")
        self.known = ttk.Label(top, text="", style="Good.TLabel")
        self.known.pack(side="left", padx=(16, 0))
        for r, pair in enumerate(((("company", "Company"), ("name", "Name")), (("phone", "Phone"), ("email", "Email"))),
                                 start=1):
            for c, (key, label) in enumerate(pair):
                ttk.Label(cust, text=label).grid(row=r, column=c * 2, sticky="w", padx=(0 if c == 0 else 18, 6), pady=3)
                ttk.Entry(cust, textvariable=self.vars[key], width=30, font=FONT).grid(row=r, column=c * 2 + 1,
                                                                                      sticky="w", pady=3)
        ttk.Label(cust, text="At least one of company, name, phone or email. Company is kept with the offer only.",
                  style="Small.TLabel").grid(row=3, column=0, columnspan=4, sticky="w", pady=(4, 0))

        self.texts = {}
        for r, (key, label, hint) in enumerate((("wants", "What they want", "needed"),
                                                ("offered", "What we offered", "may stay empty while you work it out")),
                                               start=1):
            head = ttk.Frame(body)
            head.grid(row=r * 2 - 1, column=0, sticky="w", pady=(14, 4))
            ttk.Label(head, text=label, style="Head.TLabel").pack(side="left")
            ttk.Label(head, text=hint, style="Small.TLabel").pack(side="left", padx=(10, 0))
            t = tk.Text(body, height=4, width=92, wrap="word", font=FONT, background=theme.FIELD,
                        foreground=theme.TEXT, insertbackground=theme.TEXT, selectbackground=theme.SELECT,
                        relief="flat", highlightthickness=1, highlightbackground=theme.BORDER,
                        highlightcolor=theme.PRIMARY, padx=8, pady=6, undo=True)
            t.grid(row=r * 2, column=0, sticky="we")
            t.bind("<KeyRelease>", lambda _e: self.check())
            t.bind("<<Paste>>", lambda _e: self.win.after(10, self.check), add="+")
            self.texts[key] = t

        row = ttk.Frame(body)
        row.grid(row=5, column=0, sticky="w", pady=(14, 0))
        ttk.Label(row, text="Price (EUR)", style="Head.TLabel").pack(side="left")
        ttk.Entry(row, textvariable=self.vars["price"], width=12, font=FONT).pack(side="left", padx=(10, 0))
        ttk.Label(row, text="Empty while you work it out: the list says “no price yet”.", style="Small.TLabel").pack(
            side="left", padx=(10, 0))
        row = ttk.Frame(body)
        row.grid(row=6, column=0, sticky="w", pady=(12, 0))
        ttk.Label(row, text="Status", style="Head.TLabel").pack(side="left", padx=(0, 14))
        self.status_buttons = {}
        for value in offers.STATUSES:
            b = ttk.Radiobutton(row, text=offers.STATUS_TEXT[value], value=value, variable=self.status,
                                command=self.check)
            b.pack(side="left", padx=(0, 14))
            self.status_buttons[value] = b

        box = ttk.LabelFrame(body, text="Sample / design files", padding=12, style="Section.TLabelframe")
        box.grid(row=7, column=0, sticky="we", pady=(14, 0))
        drop = ttk.Frame(box)
        drop.grid(row=0, column=0, sticky="w")
        self.drop_label = tk.Label(drop, text=DROP_TEXT, background=theme.FIELD, foreground=theme.MUTED,
                                   font=("Segoe UI", 10), padx=14, pady=8, highlightthickness=2,
                                   highlightbackground=theme.PRIMARY, highlightcolor=theme.PRIMARY, anchor="w")
        self.drop_label.pack(side="left")
        ttk.Button(drop, text="Choose file…", command=self.choose).pack(side="left", padx=(10, 0))
        filedrop.target(self.drop_label, lambda paths, x, y: self.dropped(paths))
        filedrop.target(box, lambda paths, x, y: self.dropped(paths))
        self.file_rows = ttk.Frame(box)
        self.file_rows.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.file_note = ttk.Label(box, text="", style="Small.TLabel")
        self.file_note.grid(row=2, column=0, sticky="w", pady=(4, 0))
        self.times = ttk.Label(body, text="", style="Small.TLabel")
        self.times.grid(row=8, column=0, sticky="w", pady=(12, 0))

        bottom = ttk.Frame(f)
        bottom.grid(row=3, column=0, sticky="we", pady=(12, 0))
        bottom.columnconfigure(0, weight=1)
        self.reason = ttk.Label(bottom, text="", style="Bad.TLabel")
        self.reason.grid(row=0, column=0, sticky="w")
        ttk.Button(bottom, text="Cancel", command=self.cancel).grid(row=0, column=1, padx=(0, 10))
        self.save_btn = ttk.Button(bottom, text="Save", style="Print.TButton", command=self.save)
        self.save_btn.grid(row=0, column=2)

        if offer:
            for k in ("company", "name", "phone", "email"):
                self.vars[k].set(offer.get(k) or "")
            self.vars["price"].set("" if offer.get("price") is None else f"{offer['price']:.2f}")
            self.status.set(offer.get("status") or "open")
            for k, t in self.texts.items():
                t.insert("1.0", offer.get(k) or "")
            self.times.config(text=offers.times_text(offer))
        else:
            self.times.config(text="Not saved yet: the first Save gives the number.")
        for key in ("phone", "email"):
            self.vars[key].trace_add("write", lambda *_: self.lookup())
        for v in self.vars.values():
            v.trace_add("write", lambda *_: self.check())
        self.lookup()
        self.show_linked()
        self.snapshot = self.values()
        self.fill_files()
        theme.on_surface(cust)
        theme.on_surface(box)
        self.check()
        self.ready()

    # -------------------------------------------------------------- values

    def values(self):
        out = {k: v.get().strip() for k, v in self.vars.items()}
        out.update({k: t.get("1.0", "end").strip() for k, t in self.texts.items()})
        out["status"] = self.status.get()
        return out

    def changed(self):
        return self.values() != self.snapshot or bool(self.pending)

    def check(self):
        why = offers.problem(self.values())
        self.reason.config(text=why)
        self.save_btn.state(["disabled"] if why else ["!disabled"])

    # -------------------------------------------------------------- the customer

    def lookup(self):
        """A typed phone or email of a known customer links the offer to them ("Known customer: …")."""
        c = wo.Customers().lookup(self.vars["phone"].get(), self.vars["email"].get())
        self.linked = c["id"] if c else None
        if c and not self.vars["name"].get().strip():
            self.vars["name"].set(c["name"])
        self.show_linked()

    def show_linked(self):
        c = wo.Customers().all.get(self.linked or self.picked or "")
        if c:
            self.known.config(text=f"Known customer: {c.get('name') or c['folder']} "
                                   f"({', '.join(c.get('phones', []) + c.get('emails', []))})")
        else:
            self.known.config(text="")

    def pick(self):
        c = pick_customer(self.win)
        if not c:
            return
        self.picked = c["id"]
        self.vars["name"].set(c.get("name") or "")
        self.vars["phone"].set((c.get("phones") or [""])[0])
        self.vars["email"].set((c.get("emails") or [""])[0])
        self.lookup()

    def customer_for_save(self, v):
        """The customer key to keep with the offer, False when the first-time question was closed (save nothing).
        A known phone or email links to that customer; a picked customer stays linked; a new phone or email asks
        the first-time question (Keep details makes the record; Don't keep keeps the details in offer.json only);
        a name or company only: no question, no record."""
        customers = wo.Customers()
        c = customers.lookup(v["phone"], v["email"])
        if c:
            return c["id"]
        for cid in (self.picked, (self.offer or {}).get("customer")):
            if cid and cid in customers.all:
                return cid
        if not (wo.norm_phone(v["phone"]) or wo.norm_email(v["email"])):
            return None
        if self.offer and self.offer.get("dont_keep"):
            return None  # asked before: Don't keep
        keep = ws.ask_keep(self.win)
        if keep is None:
            return False
        if not keep:
            self.dont_keep = True
            return None
        return customers.resolve(v["name"] or v["company"], v["phone"], v["email"], "auto")["id"]  # a company only:
        # the record is named after it

    # -------------------------------------------------------------- files

    def fill_files(self):
        for w in self.file_rows.winfo_children():
            w.destroy()
        items = ([(Path(p).name, Path(p), True) for p in self.pending] if not self.offer else
                 [(p.name, p, False) for p in offers.files(self.offer)])
        if not items:
            ttk.Label(self.file_rows, text="No files yet.", style="Small.TLabel").grid(row=0, column=0, sticky="w")
        for r, (name, path, pending) in enumerate(items):
            ttk.Label(self.file_rows, text=("📎 " + name) + ("   (copied in at Save)" if pending else "")).grid(
                row=r, column=0, sticky="w", pady=2)
            ttk.Button(self.file_rows, text="Open", command=lambda p=path: open_file(self.win, p)).grid(
                row=r, column=1, padx=(12, 6))
            ttk.Button(self.file_rows, text="✕", width=3, command=lambda n=name, p=path, k=pending:
                       self.remove_file(n, p, k)).grid(row=r, column=2)
        theme.on_surface(self.file_rows)

    def choose(self):
        paths = ws.choose_files(self.win, many=True, title="Choose the customer's design or sample")
        if paths:
            self.dropped(paths)

    def dropped(self, paths):
        """Dropped or chosen: folders, empty files and anything over 200 MB are refused with a message; the rest
        are taken (a new offer: listed and copied in at Save; a saved one: copied in now)."""
        problems = [p for p in (offers.drop_problem(x) for x in paths) if p]
        good = [x for x in paths if not offers.drop_problem(x)]
        if problems:
            messagebox.showwarning(parent=self.win, title="ORCA", message="Not taken:\n" + "\n".join(problems))
        if not good:
            return
        if not self.offer:
            self.pending += [x for x in good if x not in self.pending]
            self.fill_files()
            return
        self.copy(good, done=self.fill_files)

    def copy(self, paths, done):
        """Copy on a thread (a big file from a USB stick takes a while); done() on the Tk thread."""
        result = {}
        offer = self.offer
        self.copying = True
        self.file_note.config(text=f"Copying {len(paths)} file{'s' if len(paths) > 1 else ''}…")

        def work():
            failed = []
            for src in paths:
                try:
                    offers.add_file(offer, src)
                except OSError as e:
                    failed.append(f"{Path(src).name}: {e}")
            result["failed"] = failed

        def wait():
            if "failed" not in result:
                self.win.after(100, wait)
                return
            self.copying = False
            try:
                self.file_note.config(text="")
            except tk.TclError:
                pass
            if result["failed"]:
                messagebox.showwarning(parent=self.win, title="ORCA", message="Not copied:\n" + "\n".join(result["failed"]))
            done()

        threading.Thread(target=work, daemon=True).start()
        self.win.after(100, wait)

    def remove_file(self, name, path, pending):
        if pending:
            self.pending = [p for p in self.pending if Path(p) != path]
            self.fill_files()
            return
        if not messagebox.askyesno(parent=self.win, title="ORCA",
                                   message=f"Remove {name} from this offer? It goes to the Recycle Bin."):
            return
        try:
            offers.remove_file(self.offer, name)
        except OSError as e:
            messagebox.showwarning(parent=self.win, title="ORCA", message=str(e))
        self.fill_files()

    # -------------------------------------------------------------- Save / Cancel

    def save(self):
        v = self.values()
        why = offers.problem(v)
        if why:
            self.check()
            return
        self.dont_keep = False
        cid = self.customer_for_save(v)
        if cid is False:
            return  # the first-time question was closed: nothing is saved
        try:
            if self.offer:
                offer = offers.update(self.offer, v, cid)
            else:
                offer = offers.create(v, cid)
            if self.dont_keep:
                offer["dont_keep"] = True
                offers.save(offer)
        except OSError as e:
            messagebox.showwarning(parent=self.win, title="ORCA", message=f"Could not save the offer.\n\n{e}")
            return
        self.offer = self.saved = offer
        if self.pending:
            paths, self.pending = list(self.pending), []
            self.copy(paths, done=self.back)
            return
        self.back()

    def cancel(self):
        """Asks only when something was changed; a new offer's files are not copied."""
        if self.changed() and not messagebox.askyesno(parent=self.win, title="ORCA",
                                                      message="Leave without saving? The changes are thrown away."):
            return
        self.pending = []
        self.back()


def open_offer(ctx, number, on_back):
    """Open… from elsewhere (the Customers screen)."""
    return OfferForm(ctx, offers.get(number), on_back=on_back)
