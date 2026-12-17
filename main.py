import sys

from system import TaxiBookingSystem
from Models import money


def ask(prompt):
    return input(prompt).strip()


def ask_int(prompt):
    value = ask(prompt)
    try:
        return int(value)
    except ValueError:
        raise ValueError("Please enter a whole number.")


def ask_float(prompt):
    value = ask(prompt)
    try:
        return float(value)
    except ValueError:
        raise ValueError("Please enter a number.")


def show_bookings(system, bookings):
    if not bookings:
        print("  No bookings found.")
        return
    for b in bookings:
        ride = system.ride_for_booking(b.booking_id)
        driver = ride.driver_id or "unassigned"
        print(f"  {b.booking_id} | {b.date} {b.time} | {b.pickup} -> {b.destination} "
              f"| {b.distance_km} km | fare {money(ride.fare)} | "
              f"ride {ride.ride_id}: {ride.status} | driver: {driver} | {b.status}")


def show_rides(rides):
    if not rides:
        print("  No rides found.")
        return
    for r in rides:
        print(f"  {r.ride_id} | {r.start_time:%Y-%m-%d %H:%M} | "
              f"booking {r.booking_id} | {r.status}")


# ---------- customer menu ----------

def customer_menu(system, customer):
    while True:
        print(f"\n--- Customer: {customer.name} ---")
        print("1. Book a ride")
        print("2. View my bookings")
        print("3. Update a booking")
        print("4. Cancel a booking")
        print("5. Pay for a completed ride")
        print("6. Add a tip for a paid ride")
        print("7. Rate my driver")
        print("0. Log out")
        choice = ask("Choose: ")
        try:
            if choice == "1":
                pickup = ask("Pickup location: ")
                destination = ask("Destination: ")
                distance = ask_float("Distance (km): ")
                # Date and time are set automatically when the ride is booked.
                booking, ride = system.book_ride(customer, pickup, destination,
                                                 None, None, distance)
                print(f"Booked. Booking {booking.booking_id}, ride {ride.ride_id}. "
                      f"Fare: {money(ride.fare)}. Booking time: {booking.date} {booking.time}.")
            elif choice == "2":
                show_bookings(system, system.customer_bookings(customer))
            elif choice == "3":
                show_bookings(system, system.customer_bookings(customer))
                booking_id = ask("Booking ID to update: ")
                pickup = ask("New pickup location: ")
                destination = ask("New destination: ")
                distance = ask_float("New distance (km): ")
                booking = system.bookings.get(booking_id)
                if booking is None:
                    raise ValueError("Booking not found.")
                # The booking time is kept as it was when the booking was made.
                system.update_booking(customer, booking_id, pickup, destination,
                                      booking.date, booking.time, distance)
                print("Booking updated.")
            elif choice == "4":
                show_bookings(system, system.customer_bookings(customer))
                system.cancel_booking(customer, ask("Booking ID to cancel: "))
                print("Booking cancelled.")
            elif choice == "5":
                ride_id = ask("Ride ID to pay for: ")
                payment = system.make_payment(customer, ride_id)
                print(f"Payment {payment.payment_id} recorded: {money(payment.payment_amount)}.")
            elif choice == "6":
                ride_id = ask("Ride ID: ")
                amount = ask_int("Tip amount (whole rupees): ")
                tip = system.add_tip(customer, ride_id, amount)
                print(f"Tip {tip.tip_id} of {money(tip.amount)} added for the driver.")
            elif choice == "7":
                ride_id = ask("Ride ID: ")
                score = ask_int("Score (1 to 5): ")
                review = ask("Review (optional): ")
                system.rate_driver(customer, ride_id, score, review)
                print("Thank you. Your rating has been saved.")
            elif choice == "0":
                return
            else:
                print("Invalid choice.")
        except ValueError as e:
            print(f"Error: {e}")


# ---------- driver menu ----------

DRIVER_ACTIONS = {
    "a": ("accept_ride", "Accept"),
    "r": ("reject_ride", "Reject"),
    "p": ("pick_customer", "Pick up customer"),
    "d": ("drop_customer", "Drop off customer"),
    "c": ("update_ride_status", "Mark ride completed"),
}


def driver_menu(system, driver):
    while True:
        print(f"\n--- Driver: {driver.name} ---")
        print("1. View my rides")
        print("2. Accept or reject a ride")
        print("3. Pick up customer / drop off / mark completed")
        print("4. View my tips and confirm receipt")
        print("0. Log out")
        choice = ask("Choose: ")
        try:
            if choice == "1":
                show_rides(system.driver_rides(driver))
            elif choice == "2":
                show_rides(system.driver_rides(driver))
                ride_id = ask("Ride ID: ")
                step = ask("a = accept, r = reject: ").lower()
                if step not in ("a", "r"):
                    raise ValueError("Enter a or r.")
                action = "accept_ride" if step == "a" else "reject_ride"
                system.driver_action(driver, ride_id, action)
                print("Ride accepted." if step == "a"
                      else "Ride rejected. Admin will assign another driver.")
            elif choice == "3":
                show_rides(system.driver_rides(driver))
                ride_id = ask("Ride ID: ")
                step = ask("p = pick up, d = drop off, c = completed: ").lower()
                if step not in ("p", "d", "c"):
                    raise ValueError("Enter p, d or c.")
                action, label = DRIVER_ACTIONS[step]
                system.driver_action(driver, ride_id, action)
                print(f"{label}: done.")
            elif choice == "4":
                tips = system.driver_tips(driver)
                if not tips:
                    print("  No tips yet.")
                for t in tips:
                    state = "received" if t.received else "not yet confirmed"
                    print(f"  {t.tip_id} | ride {t.ride_id} | {money(t.amount)} | {state}")
                tip_id = ask("Tip ID to confirm receipt (blank to skip): ")
                if tip_id:
                    system.receive_tip(driver, tip_id)
                    print("Tip receipt confirmed.")
            elif choice == "0":
                return
            else:
                print("Invalid choice.")
        except ValueError as e:
            print(f"Error: {e}")


# ---------- administrator menu ----------

def admin_menu(system, admin):
    while True:
        print(f"\n--- Administrator: {admin.name} ---")
        print("1. View all bookings")
        print("2. Assign a driver to a ride (new or rejected)")
        print("3. Manage drivers")
        print("4. Manage payments")
        print("5. Manage ratings")
        print("0. Log out")
        choice = ask("Choose: ")
        try:
            if choice == "1":
                show_bookings(system, system.all_bookings())
            elif choice == "2":
                show_rides([r for r in system.rides.values()
                            if r.status in ("requested", "rejected")])
                ride_id = ask("Ride ID: ")
                print("Drivers:")
                for d in system.available_drivers():
                    print(f"  {d.user_id} - {d.name}")
                driver_id = ask("Driver ID: ")
                system.assign_driver(ride_id, driver_id)
                print("Driver assigned.")
            elif choice == "3":
                for d in system.available_drivers():
                    active = len(system.driver_rides(d))
                    print(f"  {d.user_id} | {d.name} | licence {d.license_no} | "
                          f"active rides: {active}")
            elif choice == "4":
                payments = system.all_payments()
                if not payments:
                    print("  No payments yet.")
                for p in payments:
                    print(f"  {p.payment_id} | ride {p.ride_id} | {money(p.payment_amount)}")
            elif choice == "5":
                ratings = system.all_ratings()
                if not ratings:
                    print("  No ratings yet.")
                for r in ratings:
                    print(f"  {r.rating_id} | ride {r.ride_id} | driver {r.driver_id} | "
                          f"score {r.score} | {r.review}")
            elif choice == "0":
                return
            else:
                print("Invalid choice.")
        except ValueError as e:
            print(f"Error: {e}")


# ---------- login and registration ----------

def login_flow(system, role):
    email = ask("Email: ")
    password = ask("Password: ")
    user = system.login(email, password, role)
    if user is None:
        print("Login failed. Check your email and password.")
    return user


def register_driver_flow(system):
    print("\n-- Driver registration --")
    try:
        account = system.register_driver(ask("Name: "), ask("Email: "),
                                         ask("Password: "), ask("Licence number: "))
        print(f"Registered. Your ID is {account.user_id}. You can now log in.")
    except ValueError as e:
        print(f"Error: {e}")


def run_text_menu():
    system = TaxiBookingSystem()
    print("=== Taxi Booking System ===")
    try:
        while True:
            print("\n1. Customer login")
            print("2. Register as customer")
            print("3. Driver login")
            print("4. Administrator login")
            print("5. Register as driver")
            print("0. Exit")
            choice = ask("Choose: ")

            if choice == "1":
                user = login_flow(system, "customer")
                if user:
                    customer_menu(system, user)
            elif choice == "2":
                try:
                    print("\n-- Registration --")
                    system.register_customer(
                        ask("Name: "), ask("Address: "), ask("Phone: "),
                        ask("Email: "), ask("Password: "))
                    print("Registered. You can now log in.")
                except ValueError as e:
                    print(f"Error: {e}")
            elif choice == "3":
                user = login_flow(system, "driver")
                if user:
                    driver_menu(system, user)
            elif choice == "4":
                user = login_flow(system, "admin")
                if user:
                    admin_menu(system, user)
            elif choice == "5":
                register_driver_flow(system)
            elif choice == "0":
                break
            else:
                print("Invalid choice.")
    finally:
        system.save()
        system.close()
        print("Data saved. Goodbye.")


def run_window():
    from gui import TaxiApp
    app = TaxiApp()
    app.mainloop()


if __name__ == "__main__":
    if "--text" in sys.argv:
        run_text_menu()     # terminal menu
    else:
        run_window()        # graphical window (default)