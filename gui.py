import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime

from system import TaxiBookingSystem
from Models import money, calculate_fare, COMPLETED, REQUESTED, REJECTED

# ---------- colour palette ----------
NAVY = "#12263A"        # header and brand panel
BLUE = "#1E6FD9"        # primary buttons
BLUE_DARK = "#1555A8"
BG = "#F3F6FB"          # window background
CARD = "#FFFFFF"        # cards
TEXT = "#1E2A38"
MUTED = "#6B7A90"
GREEN = "#2E9E5B"
GREEN_DARK = "#1F7A44"
RED = "#E0474C"
RED_DARK = "#B93237"
AMBER = "#F59E0B"
AMBER_DARK = "#C77C06"
PURPLE = "#7C4DFF"
PURPLE_DARK = "#5E35B1"
TEAL = "#00897B"
GREY = "#8593A6"
GREY_DARK = "#5F6B7D"
SELECTED = "#CFE4FF"

FONT = "Segoe UI"

# Colour of each ride status in the tables: (background, text colour)
STATUS_STYLE = {
    "requested": ("#FFF4DC", "#A15C00"),
    "assigned": ("#E3EFFF", "#1555A8"),
    "rejected": ("#FDE7E8", "#B93237"),
    "accepted": ("#DDF5EF", "#00695C"),
    "pickup": ("#E8E6FF", "#3F3AA8"),
    "dropped": ("#F3E5FB", "#6A1B9A"),
    "completed": ("#E2F6E9", "#1F7A44"),
    "cancelled": ("#ECEFF3", "#5F6B7D"),
}

ACTIVE_STATUSES = ("requested", "assigned", "rejected", "accepted", "pickup", "dropped")

# What the next step is for each ride status
NEXT_STEP = {
    "requested": "Waiting for a free driver (admin can assign one)",
    "assigned": "Driver must press Accept, or customer can press End ride",
    "rejected": "Driver rejected it. Admin will assign another driver",
    "accepted": "Driver must press Pick up, or customer can press End ride",
    "pickup": "Driver must press Drop off, or customer can press End ride",
    "dropped": "Driver must press Completed, or customer can press End ride",
    "completed": "Ready for payment",
    "cancelled": "Cancelled",
}


class TaxiApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Taxi Booking System - Nepal")
        self.geometry("1200x680")
        self.minsize(1040, 600)
        self.configure(bg=BG)
        self.setup_styles()
        self.system = TaxiBookingSystem()
        self.current_user = None
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_login()

    # ---------- styling ----------

    def setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=TEXT, font=(FONT, 11))
        style.configure("Card.TLabel", background=CARD, foreground=TEXT, font=(FONT, 11))
        style.configure("Title.TLabel", background=CARD, foreground=NAVY, font=(FONT, 22, "bold"))
        style.configure("CardTitle.TLabel", background=CARD, foreground=NAVY, font=(FONT, 14, "bold"))
        style.configure("Section.TLabel", background=BG, foreground=NAVY, font=(FONT, 14, "bold"))
        style.configure("Fare.TLabel", background=CARD, foreground=GREEN_DARK, font=(FONT, 13, "bold"))
        style.configure("Hint.TLabel", background=CARD, foreground=MUTED, font=(FONT, 10, "italic"))
        style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=(FONT, 10))
        style.configure("Selected.TLabel", background=CARD, foreground=NAVY, font=(FONT, 11, "bold"))
        self.make_button_style(style, "Primary", BLUE, BLUE_DARK)
        self.make_button_style(style, "Accept", GREEN, GREEN_DARK)
        self.make_button_style(style, "Danger", RED, RED_DARK)
        self.make_button_style(style, "Neutral", GREY, GREY_DARK)
        self.make_button_style(style, "Purple", PURPLE, PURPLE_DARK)
        style.configure("TEntry", padding=6, font=(FONT, 11))
        style.configure("TCombobox", padding=6, font=(FONT, 11))
        style.configure("Treeview", background=CARD, fieldbackground=CARD,
                        foreground=TEXT, rowheight=32, font=(FONT, 10), borderwidth=0)
        style.configure("Treeview.Heading", background=NAVY, foreground="white",
                        font=(FONT, 10, "bold"), relief="flat", padding=(8, 8))
        style.map("Treeview", background=[("selected", SELECTED)],
                  foreground=[("selected", TEXT)])
        style.map("Treeview.Heading", background=[("active", BLUE)])

    def make_button_style(self, style, name, color, hover):
        style.configure(f"{name}.TButton", background=color, foreground="white",
                        font=(FONT, 10, "bold"), padding=(14, 8), borderwidth=0, focusthickness=0)
        style.map(f"{name}.TButton",
                  background=[("active", hover), ("pressed", hover)],
                  foreground=[("disabled", "#DDDDDD")])

    def fill(self, table, rows):
        """rows: (id, values) or (id, values, status). Rows get a colour from their status."""
        table.delete(*table.get_children())
        for i, row in enumerate(rows):
            iid, values = row[0], row[1]
            status = row[2] if len(row) > 2 else None
            if status in STATUS_STYLE:
                tag = f"s_{status}"
            else:
                tag = "odd" if i % 2 else "even"
            table.insert("", "end", iid=iid, values=values, tags=(tag,))

    # ---------- helpers ----------

    def clear(self):
        self.unbind("<Return>")
        for widget in self.winfo_children():
            widget.destroy()

    def on_close(self):
        self.system.save()
        self.system.close()
        self.destroy()

    def header(self, text):
        bar = tk.Frame(self, bg=NAVY)
        bar.pack(fill="x")
        left = tk.Frame(bar, bg=NAVY)
        left.pack(side="left", padx=20, pady=14)
        tk.Label(left, text="TAXI BOOKING", bg=NAVY, fg="#8FB8FF",
                 font=(FONT, 9, "bold")).pack(anchor="w")
        tk.Label(left, text=text, bg=NAVY, fg="white",
                 font=(FONT, 16, "bold")).pack(anchor="w")
        tk.Button(bar, text="Log out", command=self.logout, bg=AMBER, fg="white",
                  activebackground=AMBER_DARK, activeforeground="white", relief="flat",
                  font=(FONT, 10, "bold"), padx=16, pady=6,
                  cursor="hand2").pack(side="right", padx=20)

    def logout(self):
        self.current_user = None
        self.show_login()

    def run_action(self, action, parent=None):
        """Run an action. Validation errors and database errors are both shown
        in a message box, so a failed action is never silent."""
        try:
            return action()
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=parent or self)
            return None
        except Exception as e:
            print("Save error:", repr(e))
            messagebox.showerror("Could not save", f"Database error:\n{e}",
                                 parent=parent or self)
            return None

    def make_table(self, parent, columns, height=14):
        table = ttk.Treeview(parent, columns=list(columns), show="headings", height=height)
        for col, width in columns.items():
            table.heading(col, text=col)
            table.column(col, width=width, anchor="w")
        table.tag_configure("even", background=CARD)
        table.tag_configure("odd", background="#F7FAFF")
        for status, (bg, fg) in STATUS_STYLE.items():
            table.tag_configure(f"s_{status}", background=bg, foreground=fg)
        table.pack(fill="both", expand=True, pady=(4, 8))
        return table

    def selected_id(self, table, label="item"):
        selection = table.selection()
        if not selection:
            messagebox.showwarning("Nothing selected", f"Please select a {label} first.")
            return None
        return selection[0]

    def make_card(self, parent=None, padding=24):
        """A white rounded-looking panel on the background."""
        return ttk.Frame(parent or self, style="Card.TFrame", padding=padding)

    def make_stats(self, parent, specs):
        """Summary cards. specs is a list of (caption, colour). Returns the value labels."""
        bar = tk.Frame(parent, bg=BG)
        bar.pack(fill="x", pady=(0, 14))
        labels = []
        for caption, color in specs:
            card = tk.Frame(bar, bg=color, padx=20, pady=12)
            card.pack(side="left", fill="x", expand=True, padx=6)
            value = tk.Label(card, text="0", bg=color, fg="white", font=(FONT, 22, "bold"))
            value.pack(anchor="w")
            tk.Label(card, text=caption, bg=color, fg="white", font=(FONT, 10)).pack(anchor="w")
            labels.append(value)
        return labels

    @staticmethod
    def set_stats(labels, values):
        for label, value in zip(labels, values):
            label.config(text=str(value))

    def button_row(self, parent, buttons):
        """buttons: list of (text, command, style). Returns the frame."""
        row = tk.Frame(parent, bg=CARD)
        for text, command, style in buttons:
            ttk.Button(row, text=text, style=f"{style}.TButton", command=command).pack(side="left", padx=4)
        return row

    # ---------- login and registration ----------

    def show_login(self):
        self.clear()
        self.user = None
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True)

        brand = tk.Frame(wrap, bg=NAVY, width=420)
        brand.pack(side="left", fill="y")
        brand.pack_propagate(False)
        tk.Label(brand, text="TAXI", bg=NAVY, fg="#8FB8FF",
                 font=(FONT, 12, "bold")).pack(anchor="w", padx=40, pady=(120, 0))
        tk.Label(brand, text="Booking System", bg=NAVY, fg="white",
                 font=(FONT, 28, "bold")).pack(anchor="w", padx=40)
        tk.Label(brand, text="Book rides across Nepal, track your driver,\n"
                             "pay and rate your trip in one place.",
                 bg=NAVY, fg="#C9D6EA", font=(FONT, 12), justify="left").pack(anchor="w", padx=40, pady=18)

        right = tk.Frame(wrap, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        card = self.make_card(right, padding=40)
        card.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(card, text="Welcome back", style="Title.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        ttk.Label(card, text="Log in to continue", style="Card.TLabel").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, 18))
        ttk.Label(card, text="Email", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=(0, 2))
        email = ttk.Entry(card, width=34)
        email.grid(row=3, column=0, columnspan=2, sticky="we", ipady=4)
        ttk.Label(card, text="Password", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=(12, 2))
        password = ttk.Entry(card, width=34, show="*")
        password.grid(row=5, column=0, columnspan=2, sticky="we", ipady=4)
        ttk.Label(card, text="Role", style="Card.TLabel").grid(row=6, column=0, sticky="w", pady=(12, 2))
        role = tk.StringVar(value="customer")
        ttk.Combobox(card, textvariable=role, state="readonly", width=32,
                     values=["customer", "driver", "admin"]).grid(row=7, column=0, columnspan=2,
                                                                  sticky="we", ipady=3)

        def do_login():
            user = self.system.login(email.get().strip(), password.get(), role.get())
            if user is None:
                messagebox.showerror("Login failed", "Check your email, password and role.")
                return
            self.current_user = user
            self.clear()
            if user.role() == "customer":
                self.show_customer()
            elif user.role() == "driver":
                self.show_driver()
            else:
                self.show_admin()

        buttons = tk.Frame(card, bg=CARD)
        buttons.grid(row=8, column=0, columnspan=2, sticky="we", pady=(22, 0))
        ttk.Button(buttons, text="Log in", style="Primary.TButton",
                   command=do_login).pack(fill="x", pady=4)
        ttk.Button(buttons, text="Create customer account", style="Accept.TButton",
                   command=lambda: self.show_register("customer")).pack(fill="x", pady=4)
        ttk.Button(buttons, text="Register as driver", style="Neutral.TButton",
                   command=lambda: self.show_register("driver")).pack(fill="x", pady=4)
        email.focus_set()
        self.bind("<Return>", lambda _e: do_login())

    def show_register(self, role="customer"):
        """Registration form for a customer or a driver. Any number can register."""
        self.clear()
        is_driver = role == "driver"
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True)
        card = self.make_card(wrap, padding=40)
        card.place(relx=0.5, rely=0.5, anchor="center")

        title = "Driver registration" if is_driver else "Customer registration"
        ttk.Label(card, text=title, style="Title.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 18))
        if is_driver:
            labels = ["Name", "Email", "Password", "Licence number"]
        else:
            labels = ["Name", "Address", "Phone", "Email", "Password"]
        fields = {}
        for i, label in enumerate(labels, start=1):
            ttk.Label(card, text=label, style="Card.TLabel").grid(row=i * 2 - 1, column=0,
                                                                   sticky="w", pady=(8, 2))
            entry = ttk.Entry(card, width=36, show="*" if label == "Password" else "")
            entry.grid(row=i * 2, column=0, columnspan=2, sticky="we", ipady=3)
            fields[label] = entry

        def do_register():
            if is_driver:
                account = self.run_action(lambda: self.system.register_driver(
                    fields["Name"].get().strip(), fields["Email"].get().strip(),
                    fields["Password"].get(), fields["Licence number"].get().strip()),
                    parent=self)
            else:
                account = self.run_action(lambda: self.system.register_customer(
                    fields["Name"].get().strip(), fields["Address"].get().strip(),
                    fields["Phone"].get().strip(), fields["Email"].get().strip(),
                    fields["Password"].get()), parent=self)
            if account is not None:
                messagebox.showinfo("Registered",
                                    f"Registration complete. Your ID is {account.user_id}.\n"
                                    "You can now log in.")
                self.show_login()

        buttons = tk.Frame(card, bg=CARD)
        buttons.grid(row=len(labels) * 2 + 1, column=0, columnspan=2, sticky="we", pady=(24, 0))
        ttk.Button(buttons, text="Register", style="Accept.TButton",
                   command=do_register).pack(fill="x", pady=4)
        ttk.Button(buttons, text="Back to login", style="Neutral.TButton",
                   command=self.show_login).pack(fill="x", pady=4)

    # ---------- customer ----------

    def tip_for_ride(self, ride_id):
        """The tip amount for a ride (0 if no tip was given)."""
        tip = next((t for t in self.system.tips.values() if t.ride_id == ride_id), None)
        return tip.amount if tip else 0

    def show_customer(self):
        self.clear()
        customer = self.current_user
        self.header(f"Hello, {customer.name}")
        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)

        stats = self.make_stats(body, [("Active rides", BLUE), ("Completed", GREEN),
                                       ("Cancelled", GREY)])

        actions = self.make_card(body, padding=12)
        actions.pack(side="bottom", fill="x", pady=(12, 0))

        card = self.make_card(body, padding=14)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text="My bookings", style="CardTitle.TLabel").pack(anchor="w")
        table = self.make_table(card, {"Booking": 80, "When": 150, "Route": 230, "Km": 60,
                                       "Ride status": 110, "Next step": 330,
                                       "Driver": 110, "Fare": 110, "Tip": 90, "Total": 120})

        def refresh():
            self.system.refresh()          # show the latest data from the database
            rows, active, done, cancelled = [], 0, 0, 0
            for b in self.system.customer_bookings(customer):
                ride = self.system.ride_for_booking(b.booking_id)
                tip = self.tip_for_ride(ride.ride_id)
                rows.append((b.booking_id, (
                    b.booking_id, f"{b.date} {b.time}", f"{b.pickup} -> {b.destination}",
                    b.distance_km, ride.status, NEXT_STEP.get(ride.status, ""),
                    ride.driver_id or "unassigned", money(ride.fare),
                    money(tip) if tip else "-", money(ride.fare + tip)), ride.status))
                if ride.status in ACTIVE_STATUSES:
                    active += 1
                elif ride.status == COMPLETED:
                    done += 1
                elif ride.status == "cancelled":
                    cancelled += 1
            self.fill(table, rows)
            self.set_stats(stats, [active, done, cancelled])

        def selected_ride_id():
            booking_id = self.selected_id(table, "booking")
            if booking_id is None:
                return None
            return self.system.ride_for_booking(booking_id).ride_id

        def book():
            self.booking_form("Book a ride", None, refresh)

        def update():
            booking_id = self.selected_id(table, "booking")
            if booking_id:
                self.booking_form("Update booking", booking_id, refresh)

        def cancel():
            booking_id = self.selected_id(table, "booking")
            if booking_id and messagebox.askyesno("Cancel", f"Cancel booking {booking_id}?"):
                if self.run_action(lambda: self.system.cancel_booking(customer, booking_id)) is not None:
                    refresh()

        def end_ride():
            ride_id = selected_ride_id()
            if not ride_id:
                return
            if self.run_action(lambda: self.system.end_ride(customer, ride_id)) is not None:
                messagebox.showinfo("Ride ended",
                                    f"Ride {ride_id} is now completed.\n"
                                    "You can press Pay now.")
                refresh()

        def pay():
            ride_id = selected_ride_id()
            if not ride_id:
                return
            ride = self.system.rides[ride_id]
            if ride.status != COMPLETED:
                messagebox.showinfo("Not ready yet",
                                    f"Current status: {ride.status}\n"
                                    f"{NEXT_STEP.get(ride.status, '')}.\n\n"
                                    "Press End ride first, or wait for the driver to complete it.")
                return
            payment = self.run_action(lambda: self.system.make_payment(customer, ride_id))
            if payment is not None:
                messagebox.showinfo("Paid", f"Payment of {money(payment.payment_amount)} recorded.")
                refresh()

        def tip():
            ride_id = selected_ride_id()
            if not ride_id:
                return
            amount = simpledialog.askinteger("Add tip", "Tip amount (whole rupees):",
                                             parent=self, minvalue=1)
            if amount is not None:
                if self.run_action(lambda: self.system.add_tip(customer, ride_id, amount)):
                    messagebox.showinfo("Tip added", f"Tip of {money(amount)} added.")

        def rate():
            ride_id = selected_ride_id()
            if not ride_id:
                return
            score = simpledialog.askinteger("Rate driver", "Score (1 to 5):",
                                            parent=self, minvalue=1, maxvalue=5)
            if score is None:
                return
            review = simpledialog.askstring("Rate driver", "Review (optional):", parent=self) or ""
            if self.run_action(lambda: self.system.rate_driver(customer, ride_id, score, review)):
                messagebox.showinfo("Thank you", "Your rating has been saved.")

        self.button_row(actions, [
            ("Book ride", book, "Accept"),
            ("Update", update, "Primary"),
            ("Cancel", cancel, "Danger"),
            ("End ride", end_ride, "Primary"),
            ("Pay", pay, "Accept"),
            ("Add tip", tip, "Purple"),
            ("Rate driver", rate, "Purple"),
        ]).pack(side="left")
        ttk.Button(actions, text="Refresh", style="Neutral.TButton",
                   command=refresh).pack(side="right", padx=4)
        refresh()

    def booking_form(self, title, booking_id, on_done):
        customer = self.current_user
        existing = self.system.bookings.get(booking_id) if booking_id else None
        win = tk.Toplevel(self, bg=BG)
        win.title(title)
        win.transient(self)
        win.grab_set()
        win.geometry("600x680")
        frame = self.make_card(win, padding=26)
        frame.pack(padx=14, pady=14, fill="both", expand=True)

        ttk.Label(frame, text=title, style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        pickup_entry = ttk.Entry(frame, width=40)
        dest_entry = ttk.Entry(frame, width=40)
        km_entry = ttk.Entry(frame, width=40)
        if existing:
            pickup_entry.insert(0, existing.pickup)
            dest_entry.insert(0, existing.destination)
            km_entry.insert(0, str(existing.distance_km))
        else:
            km_entry.insert(0, "5")

        ttk.Label(frame, text="Pickup location", style="Card.TLabel").grid(row=1, column=0, sticky="w")
        pickup_entry.grid(row=2, column=0, columnspan=2, sticky="we", ipady=3, pady=(0, 8))
        ttk.Label(frame, text="Destination", style="Card.TLabel").grid(row=3, column=0, sticky="w")
        dest_entry.grid(row=4, column=0, columnspan=2, sticky="we", ipady=3, pady=(0, 8))
        ttk.Label(frame, text="Distance (km)", style="Card.TLabel").grid(row=5, column=0, sticky="w")
        km_entry.grid(row=6, column=0, columnspan=2, sticky="we", ipady=3, pady=(0, 8))

        ttk.Label(frame, text="Booking time is set automatically when you book.",
                  style="Hint.TLabel").grid(row=10, column=0, columnspan=2, sticky="w", pady=(6, 2))
        fare_label = ttk.Label(frame, text="", style="Fare.TLabel")
        fare_label.grid(row=11, column=0, columnspan=2, sticky="w", pady=6)

        pickup_entry.focus_set()

        def show_fare(*_):
            try:
                km = float(km_entry.get())
                fare_label.config(text=f"Estimated fare: {money(calculate_fare(km))}")
            except ValueError:
                fare_label.config(text="")

        km_entry.bind("<KeyRelease>", show_fare)
        show_fare()

        def save():
            pickup_text = pickup_entry.get().strip()
            dest_text = dest_entry.get().strip()
            try:
                distance = float(km_entry.get().strip())
            except ValueError:
                messagebox.showerror("Distance missing",
                                     "Please type the distance in km, for example 5.5",
                                     parent=win)
                return
            if existing:
                result = self.run_action(
                    lambda: self.system.update_booking(customer, booking_id, pickup_text,
                                                       dest_text, existing.date,
                                                       existing.time, distance),
                    parent=win)
            else:
                result = self.run_action(
                    lambda: self.system.book_ride(customer, pickup_text, dest_text,
                                                  None, None, distance),
                    parent=win)
            if result is not None:
                if existing:
                    messagebox.showinfo("Saved", "Booking updated.", parent=win)
                else:
                    booking, ride = result
                    if ride.driver_id:
                        driver = self.system.users[ride.driver_id]
                        driver_text = f"Driver assigned: {driver.name} ({driver.user_id})"
                    else:
                        driver_text = "No free driver right now. Admin will assign one."
                    messagebox.showinfo("Saved",
                                        f"Ride booked.\nBooking: {booking.booking_id}\n"
                                        f"Ride: {ride.ride_id}\nFare: {money(ride.fare)}\n"
                                        f"{driver_text}\n"
                                        "Press End ride when the trip is finished, then Pay.",
                                        parent=win)
                win.destroy()
                on_done()

        buttons = tk.Frame(frame, bg=CARD)
        buttons.grid(row=12, column=0, columnspan=2, sticky="we", pady=(14, 0))
        ttk.Button(buttons, text="Save booking", style="Accept.TButton",
                   command=save).pack(side="left", padx=4)
        ttk.Button(buttons, text="Close", style="Neutral.TButton",
                   command=win.destroy).pack(side="left", padx=4)

    # ---------- driver ----------

    def show_driver(self):
        """Driver screen: new ride requests (Accept / Reject), then the trip steps."""
        self.clear()
        driver = self.current_user
        self.header(f"Driver: {driver.name}")
        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)

        stats = self.make_stats(body, [("New requests", AMBER), ("Active trips", BLUE),
                                       ("Completed", GREEN)])

        req_card = self.make_card(body, padding=14)
        req_card.pack(fill="x")
        ttk.Label(req_card, text="New ride requests", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(req_card, text="Select a request, then press Accept ride or Reject ride.",
                  style="Hint.TLabel").pack(anchor="w")
        req_table = self.make_table(req_card, {"Ride": 70, "Start": 150, "Route": 330,
                                               "Km": 70, "Fare": 130}, height=4)
        req_buttons = tk.Frame(req_card, bg=CARD)
        req_buttons.pack(fill="x", pady=(0, 4))

        trip_card = self.make_card(body, padding=14)
        trip_card.pack(fill="both", expand=True, pady=(14, 0))
        ttk.Label(trip_card, text="My trips", style="CardTitle.TLabel").pack(anchor="w")
        trip_buttons = tk.Frame(trip_card, bg=CARD)
        trip_buttons.pack(side="bottom", fill="x")
        trip_table = self.make_table(trip_card, {"Ride": 70, "Start": 150, "Route": 330,
                                                 "Status": 120, "Next step": 300}, height=6)

        def route_of(ride):
            b = self.system.bookings[ride.booking_id]
            return f"{b.pickup} -> {b.destination}", b.distance_km

        def refresh():
            self.system.refresh()          # show the latest data from the database
            requests, trips, active, done = [], [], 0, 0
            for r in self.system.driver_rides(driver):
                route, km = route_of(r)
                if r.status == "assigned":
                    requests.append((r.ride_id, (r.ride_id,
                                                 f"{r.start_time:%Y-%m-%d %H:%M}",
                                                 route, km, money(r.fare)), "assigned"))
                else:
                    active += 1
                    trips.append((r.ride_id, (r.ride_id,
                                              f"{r.start_time:%Y-%m-%d %H:%M}",
                                              route, r.status,
                                              NEXT_STEP.get(r.status, "")), r.status))
            for b in self.system.bookings.values():
                ride = self.system.ride_for_booking(b.booking_id)
                if ride and ride.driver_id == driver.user_id and ride.status == COMPLETED:
                    done += 1
            self.fill(req_table, requests)
            self.fill(trip_table, trips)
            self.set_stats(stats, [len(requests), active, done])

        def accept():
            ride_id = self.selected_id(req_table, "request")
            if not ride_id:
                return
            if self.run_action(lambda: self.system.driver_action(driver, ride_id, "accept_ride")):
                messagebox.showinfo("Accepted", f"You accepted ride {ride_id}.\n"
                                                "It now appears under My trips.")
                refresh()

        def reject():
            ride_id = self.selected_id(req_table, "request")
            if not ride_id:
                return
            if not messagebox.askyesno("Reject ride",
                                       f"Reject ride {ride_id}?\n"
                                       "The admin will assign another driver."):
                return
            if self.run_action(lambda: self.system.driver_action(driver, ride_id, "reject_ride")):
                messagebox.showinfo("Rejected", f"Ride {ride_id} was rejected.\n"
                                                "The admin will assign another driver.")
                refresh()

        def do_trip_step(action, expected, label):
            ride_id = self.selected_id(trip_table, "trip")
            if not ride_id:
                return
            self.system.refresh()
            ride = self.system.rides[ride_id]
            if ride.status != expected:
                messagebox.showinfo("Wrong step",
                                    f"This ride is '{ride.status}'.\n"
                                    f"{NEXT_STEP.get(ride.status, 'No action needed.')}.")
                return
            if self.run_action(lambda: self.system.driver_action(driver, ride_id, action)):
                messagebox.showinfo("Done", f"{label} done.\n"
                                            f"Ride {ride_id} is now "
                                            f"'{self.system.rides[ride_id].status}'.")
                refresh()

        def confirm_tip():
            self.system.refresh()
            tips = [t for t in self.system.driver_tips(driver) if not t.received]
            if not tips:
                messagebox.showinfo("Tips", "No tips waiting to be confirmed.")
                return
            tip = tips[0]
            if messagebox.askyesno("Tip", f"Confirm receipt of {money(tip.amount)} tip ({tip.tip_id})?"):
                self.run_action(lambda: self.system.receive_tip(driver, tip.tip_id))

        self.button_row_into(req_buttons, [
            ("Accept ride", accept, "Accept"),
            ("Reject ride", reject, "Danger"),
        ])
        self.button_row_into(trip_buttons, [
            ("Pick up", lambda: do_trip_step("pick_customer", "accepted", "Pick up"), "Primary"),
            ("Drop off", lambda: do_trip_step("drop_customer", "pickup", "Drop off"), "Primary"),
            ("Completed", lambda: do_trip_step("update_ride_status", "dropped", "Completed"), "Accept"),
            ("Confirm tip", confirm_tip, "Purple"),
        ])
        ttk.Button(trip_buttons, text="Refresh", style="Neutral.TButton",
                   command=refresh).pack(side="right", padx=4)

        refresh()

    def button_row_into(self, frame, buttons):
        """Place buttons into an existing frame."""
        for text, command, style in buttons:
            ttk.Button(frame, text=text, style=f"{style}.TButton", command=command).pack(side="left", padx=4)

    # ---------- administrator ----------

    def driver_clashes(self, ride, driver_id):
        """Active rides that overlap this ride for the given driver."""
        return [o for o in self.system.rides.values()
                if o.ride_id != ride.ride_id and o.is_active()
                and o.driver_id == driver_id and ride.overlaps(o)]

    def driver_choices(self, ride):
        """Build the driver list for the admin: FREE or BUSY, with the blocking ride.
        Every registered driver is listed."""
        choices = {}
        for d in self.system.available_drivers():
            clashes = self.driver_clashes(ride, d.user_id)
            if clashes:
                ids = ", ".join(f"{c.ride_id} {c.start_time:%H:%M}-{c.end_time:%H:%M}"
                                for c in clashes)
                label = f"{d.user_id} - {d.name}  [BUSY: {ids}]"
                choices[label] = (d.user_id, False)
            else:
                label = f"{d.user_id} - {d.name}  [FREE]"
                choices[label] = (d.user_id, True)
        return choices

    def show_admin(self):
        self.clear()
        admin = self.current_user
        self.header(f"Administrator: {admin.name}")
        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)

        stats = self.make_stats(body, [("Need a driver", AMBER), ("Active rides", BLUE),
                                       ("Completed", GREEN), ("Drivers", PURPLE)])

        panel = self.make_card(body, padding=16)
        panel.pack(side="bottom", fill="x", pady=(14, 0))

        card = self.make_card(body, padding=14)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text="All bookings", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(card, text="Rows in orange need a driver (new or rejected). "
                             "Select one, then choose a FREE driver.",
                  style="Hint.TLabel").pack(anchor="w")
        table = self.make_table(card, {"Booking": 70, "Customer": 120, "When": 140,
                                       "Route": 200, "Km": 55, "Ride": 60,
                                       "Status": 110, "Driver": 170, "Fare": 120},
                                height=10)

        selected_label = ttk.Label(panel, text="Select a ride in the table above.",
                                   style="Selected.TLabel")
        selected_label.grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, 10))
        ttk.Label(panel, text="Driver:", style="Card.TLabel").grid(row=1, column=0, sticky="e")
        driver_box = ttk.Combobox(panel, state="readonly", width=60)
        driver_box.grid(row=1, column=1, sticky="w", padx=8, ipady=3)
        ttk.Label(panel, text="FREE drivers can take the ride. BUSY drivers already have "
                              "an overlapping ride.", style="Hint.TLabel").grid(
            row=2, column=0, columnspan=5, sticky="w", pady=(8, 0))

        current = {"choices": {}}

        def refresh():
            self.system.refresh()          # load every driver and ride from the database
            table.delete(*table.get_children())
            need, active, done = 0, 0, 0
            for b in self.system.all_bookings():
                ride = self.system.ride_for_booking(b.booking_id)
                cust = self.system.users.get(b.customer_id)
                driver = self.system.users.get(ride.driver_id) if ride.driver_id else None
                driver_text = f"{driver.name} ({driver.user_id})" if driver else "unassigned"
                if ride.status in (REQUESTED, REJECTED):
                    need += 1
                elif ride.status == COMPLETED:
                    done += 1
                elif ride.is_active():
                    active += 1
                tag = f"s_{ride.status}" if ride.status in STATUS_STYLE else ""
                table.insert("", "end", iid=ride.ride_id, tags=(tag,) if tag else (), values=(
                    b.booking_id, cust.name if cust else "", f"{b.date} {b.time}",
                    f"{b.pickup} -> {b.destination}", b.distance_km, ride.ride_id,
                    ride.status, driver_text, money(ride.fare)))
            driver_box.set("")
            self.set_stats(stats, [need, active, done, len(self.system.available_drivers())])
            on_select()

        def on_select(_event=None):
            ride_id = table.selection()[0] if table.selection() else None
            if not ride_id or ride_id not in self.system.rides:
                selected_label.config(text="Select a ride in the table above.")
                driver_box["values"] = []
                current["choices"] = {}
                return
            ride = self.system.rides[ride_id]
            booking = self.system.bookings[ride.booking_id]
            selected_label.config(
                text=f"Ride {ride.ride_id}: {booking.pickup} -> {booking.destination}, "
                     f"{booking.date} {booking.time}, {booking.distance_km} km, "
                     f"status: {ride.status}")
            if ride.status in (REQUESTED, REJECTED):
                current["choices"] = self.driver_choices(ride)
                driver_box["values"] = list(current["choices"].keys())
                if not current["choices"]:
                    selected_label.config(
                        text=selected_label.cget("text") + "  (No drivers are registered yet.)")
            else:
                current["choices"] = {}
                driver_box["values"] = []
                driver_box.set("")
                selected_label.config(
                    text=selected_label.cget("text") + "  (already has a driver or has ended)")

        table.bind("<<TreeviewSelect>>", on_select)

        def assign():
            ride_id = self.selected_id(table, "ride")
            if ride_id is None:
                return
            self.system.refresh()          # use the latest drivers before assigning
            ride = self.system.rides.get(ride_id)
            if ride is None:
                messagebox.showwarning("Not found", "This ride no longer exists. Press Refresh.")
                return
            if ride.status not in (REQUESTED, REJECTED):
                messagebox.showinfo("Already assigned",
                                    f"This ride is '{ride.status}'. Only rides waiting "
                                    "for a driver, or rejected rides, can be assigned.")
                return
            label = driver_box.get()
            if not label:
                messagebox.showwarning("No driver", "Choose a driver from the list.")
                return
            choices = self.driver_choices(ride)
            if label not in choices:
                messagebox.showwarning("Driver list changed",
                                       "The driver list was updated. Select the ride again.")
                return
            driver_id, free = choices[label]
            if not free:
                messagebox.showwarning("Driver busy",
                                       "This driver already has a ride at this time.\n"
                                       "Choose a driver marked [FREE].")
                return
            if self.run_action(lambda: self.system.assign_driver(ride_id, driver_id)):
                messagebox.showinfo("Assigned", f"{driver_id} assigned to ride {ride_id}.")
                refresh()

        def schedules():
            self.system.refresh()
            win = tk.Toplevel(self, bg=BG)
            win.title("Driver schedules")
            win.geometry("720x420")
            win.transient(self)
            frame = self.make_card(win, padding=14)
            frame.pack(fill="both", expand=True, padx=14, pady=14)
            ttk.Label(frame, text="Driver schedules", style="CardTitle.TLabel").pack(anchor="w")
            sched = self.make_table(frame, {"Driver": 180, "Ride": 80, "Start": 160,
                                            "End": 120, "Status": 120}, height=12)
            rows = []
            for d in self.system.available_drivers():
                active = sorted((r for r in self.system.rides.values()
                                 if r.driver_id == d.user_id and r.is_active()),
                                key=lambda r: r.start_time)
                if not active:
                    rows.append((f"free-{d.user_id}", (f"{d.name} ({d.user_id})", "-",
                                                       "-", "-", "free")))
                for r in active:
                    rows.append((f"{d.user_id}-{r.ride_id}", (
                        f"{d.name} ({d.user_id})", r.ride_id,
                        f"{r.start_time:%Y-%m-%d %H:%M}", f"{r.end_time:%H:%M}", r.status),
                        r.status))
            self.fill(sched, rows)

        def ratings_window():
            self.system.refresh()          # load the latest ratings from the database
            win = tk.Toplevel(self, bg=BG)
            win.title("Ratings and reviews")
            win.geometry("960x480")
            win.transient(self)
            frame = self.make_card(win, padding=14)
            frame.pack(fill="both", expand=True, padx=14, pady=14)
            ttk.Label(frame, text="Ratings and reviews", style="CardTitle.TLabel").pack(anchor="w")
            ttk.Label(frame, text="Customers rate a driver after the ride is completed.",
                      style="Hint.TLabel").pack(anchor="w")
            table = self.make_table(frame, {"Booking": 80, "Customer": 150, "Driver": 170,
                                            "Score": 80, "Review": 340, "Tip": 90, "Fare": 120}, height=12)
            rows, total, count = [], 0, 0
            for rating in self.system.ratings.values():
                ride = self.system.rides.get(rating.ride_id)
                booking = self.system.bookings.get(ride.booking_id) if ride else None
                if ride is None or booking is None:
                    continue
                customer = self.system.users.get(booking.customer_id)
                driver = self.system.users.get(rating.driver_id)
                driver_text = f"{driver.name} ({driver.user_id})" if driver else rating.driver_id
                rows.append((booking.booking_id, (
                    booking.booking_id,
                    customer.name if customer else "",
                    driver_text,
                    f"{rating.score} / 5",
                    rating.review or "-",
                    money(self.tip_for_ride(ride.ride_id)),
                    money(ride.fare)), "completed"))
                total += rating.score
                count += 1
            self.fill(table, rows)
            average = f"{total / count:.1f} / 5" if count else "no ratings yet"
            ttk.Label(frame, text=f"Total ratings: {count}     Average score: {average}",
                      style="Fare.TLabel").pack(anchor="w", pady=(6, 0))

        controls = tk.Frame(panel, bg=CARD)
        controls.grid(row=1, column=2, columnspan=3, sticky="e", padx=4)
        self.button_row_into(controls, [
            ("Assign driver", assign, "Accept"),
            ("Driver schedules", schedules, "Primary"),
            ("Ratings & reviews", ratings_window, "Purple"),
        ])
        ttk.Button(controls, text="Refresh", style="Neutral.TButton",
                   command=refresh).pack(side="left", padx=4)

        refresh()


def main():
    app = TaxiApp()
    app.mainloop()


if __name__ == "__main__":
    main()