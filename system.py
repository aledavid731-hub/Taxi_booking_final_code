import re
from datetime import datetime, timedelta

from Models import (Customer, Driver, Administrator, Booking, Ride, Payment, Tip,
                    Rating, RIDE_DURATION_MINUTES, REQUESTED, ASSIGNED, REJECTED,
                    ACCEPTED, PICKUP, DROPPED, COMPLETED, CANCELLED, calculate_fare)
from storage import Storage, DATABASE

# Default admin login. This account is created automatically if it is missing.
DEFAULT_ADMIN_NAME = "Administrator"
DEFAULT_ADMIN_EMAIL = "admin@gmail.com"
DEFAULT_ADMIN_PASSWORD = "12345"


EMAIL_PATTERN = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$")

# Common typing mistakes for gmail.com, mapped to the correct domain
COMMON_EMAIL_TYPOS = {
    "gmial.com": "gmail.com",
    "gmai.com": "gmail.com",
    "gmal.com": "gmail.com",
    "gamil.com": "gmail.com",
    "gnail.com": "gmail.com",
    "gmail.co": "gmail.com",
    "gmail.con": "gmail.com",
    "gmail.cm": "gmail.com",
    "gmailcom": "gmail.com",
}


def validate_email(email):
    """Checks the email format and common gmail typos. Returns the cleaned email."""
    email = email.strip().lower()
    if not EMAIL_PATTERN.match(email):
        raise ValueError("Enter a valid email address, for example name@gmail.com")
    local, domain = email.split("@", 1)
    if domain in COMMON_EMAIL_TYPOS:
        raise ValueError(f"Did you mean {local}@{COMMON_EMAIL_TYPOS[domain]}?")
    return email


class TaxiBookingSystem:
    def __init__(self, database=DATABASE, data_dir="data", reset=False):
        self.storage = Storage(database, data_dir, reset)
        self.refresh()
        self.ensure_default_admin()
        # Give drivers to any waiting rides left over from earlier runs.
        if self.assign_waiting_rides():
            self.save()

    # ---------- helpers ----------

    def refresh(self):
        """Reload everything from the database, so changes made outside
        this window are seen immediately."""
        (self.users, self.bookings, self.rides,
         self.payments, self.tips, self.ratings) = self.storage.load_all()

    def ensure_default_admin(self):
        """Add the default admin login if no admin with that email exists."""
        wanted = DEFAULT_ADMIN_EMAIL.strip().lower()
        for user in self.users.values():
            if user.role() == "admin" and user.email.strip().lower() == wanted:
                return
        uid = self._next_id("A", self.users)
        self.users[uid] = Administrator(uid, DEFAULT_ADMIN_NAME,
                                        DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD)
        self.save()

    @staticmethod
    def _next_id(prefix, existing):
        nums = [int(k[len(prefix):]) for k in existing
                if k.startswith(prefix) and k[len(prefix):].isdigit()]
        return f"{prefix}{max(nums, default=0) + 1}"

    def close(self):
        self.storage.close()

    def save(self):
        self.storage.save_all(self.users, self.bookings, self.rides,
                              self.payments, self.tips, self.ratings)

    def _after_change(self):
        """Run after any change that may free a driver: give waiting rides
        a driver automatically, then save everything."""
        self.assign_waiting_rides()
        self.save()

    def ride_for_booking(self, booking_id):
        for ride in self.rides.values():
            if ride.booking_id == booking_id:
                return ride
        return None

    def _own_booking(self, customer, booking_id):
        booking = self.bookings.get(booking_id)
        if booking is None or booking.customer_id != customer.user_id:
            raise ValueError("No booking with that ID belongs to you.")
        return booking

    def _customer_ride(self, customer, ride_id):
        ride = self.rides.get(ride_id)
        if ride is None:
            raise ValueError("Ride not found.")
        if self.bookings[ride.booking_id].customer_id != customer.user_id:
            raise ValueError("That ride is not yours.")
        return ride

    def _conflicts_for(self, ride, driver_id):
        """Return the active rides that clash with this ride for one driver."""
        clashes = []
        for other in self.rides.values():
            if (other.ride_id != ride.ride_id and other.is_active()
                    and other.driver_id == driver_id and ride.overlaps(other)):
                clashes.append(other)
        return clashes

    def _check_driver_conflict(self, ride):
        """No two active rides may overlap for the same driver."""
        clashes = self._conflicts_for(ride, ride.driver_id)
        if clashes:
            other = clashes[0]
            raise ValueError(
                f"Driver {ride.driver_id} already has ride {other.ride_id} "
                f"from {other.start_time:%Y-%m-%d %H:%M} to "
                f"{other.end_time:%H:%M}.")

    def _find_free_driver(self, ride):
        """Return the first driver who has no overlapping ride, or None.
        The ride's driver_id is set only when a free driver is found."""
        for driver in self.available_drivers():
            if not self._conflicts_for(ride, driver.user_id):
                ride.driver_id = driver.user_id
                return driver
        ride.driver_id = None
        return None

    def assign_waiting_rides(self):
        """Give a free driver to every new ride that is still waiting.
        Rejected rides are NOT given out here: the admin reassigns them.
        Returns the number of rides that were assigned."""
        assigned = 0
        for ride in self.rides.values():
            if ride.status == REQUESTED and ride.driver_id is None:
                if self._find_free_driver(ride) is not None:
                    ride.status = ASSIGNED
                    assigned += 1
        return assigned

    # ---------- registration and login ----------

    def register_customer(self, name, address, phone, email, password):
        if not all([name, address, phone, email, password]):
            raise ValueError("All fields are required.")
        email = validate_email(email)
        if any(u.email.strip().lower() == email.strip().lower()
               for u in self.users.values()):
            raise ValueError("That email is already registered.")
        uid = self._next_id("C", self.users)
        customer = Customer(uid, name, address, phone, email.strip(), password)
        self.users[uid] = customer
        self.save()
        return customer

    def register_driver(self, name, email, password, license_no):
        """Any number of drivers can register. Each gets the next free ID."""
        if not all([name, email, password, license_no]):
            raise ValueError("Name, email, password and licence number are required.")
        email = validate_email(email)
        if any(u.email.strip().lower() == email.strip().lower()
               for u in self.users.values()):
            raise ValueError("That email is already registered.")
        if any(isinstance(u, Driver) and u.license_no == license_no
               for u in self.users.values()):
            raise ValueError("That licence number is already registered.")
        uid = self._next_id("D", self.users)
        driver = Driver(uid, name, email.strip(), password, license_no)
        self.users[uid] = driver
        self._after_change()           # a new driver may take a waiting ride
        return driver

    def login(self, email, password, role):
        """Shared login for customers, drivers and administrators.
        The users are reloaded first, and the email ignores capital letters
        and spaces at the ends. The password must match exactly."""
        self.refresh()
        wanted_email = email.strip().lower()
        for user in self.users.values():
            if (user.role() == role
                    and user.email.strip().lower() == wanted_email
                    and user.password == password):
                return user
        return None

    # ---------- customer: booking ----------

    def book_ride(self, customer, pickup, destination, date=None, time=None,
                  distance_km=0.0, auto_assign=True):
        """Create a confirmed booking and a ride. Both places must be in Nepal.
        If date or time is not given, the current date and time are used.
        The fare is calculated from the distance."""
        pickup = pickup.strip()
        destination = destination.strip()
        if date is None or time is None:
            now = datetime.now()
            date = now.strftime("%Y-%m-%d")
            time = now.strftime("%H:%M")
        booking = Booking(self._next_id("B", self.bookings), customer.user_id,
                          pickup, destination, date, time, distance_km=distance_km)
        booking.confirm_booking()                       # validates the entries
        start = booking.start_datetime()
        ride = Ride(self._next_id("R", self.rides), booking.booking_id, None,
                    start, start + timedelta(minutes=RIDE_DURATION_MINUTES),
                    fare=calculate_fare(distance_km))
        self.bookings[booking.booking_id] = booking
        self.rides[ride.ride_id] = ride
        if auto_assign and self._find_free_driver(ride) is not None:
            ride.status = ASSIGNED
        self._after_change()
        return booking, ride

    def customer_bookings(self, customer):
        """Lists the customer's bookings. Waiting rides are retried first,
        so a ride gets a driver as soon as one is free."""
        if self.assign_waiting_rides():
            self.save()
        return sorted((b for b in self.bookings.values()
                       if b.customer_id == customer.user_id),
                      key=lambda b: b.start_datetime())

    def update_booking(self, customer, booking_id, pickup, destination, date, time,
                       distance_km):
        booking = self._own_booking(customer, booking_id)
        if not booking.is_active():
            raise ValueError("That booking has been cancelled.")
        ride = self.ride_for_booking(booking_id)
        if ride.status in (PICKUP, DROPPED, COMPLETED):
            raise ValueError("A ride that has started cannot be changed.")
        pickup = pickup.strip()
        destination = destination.strip()
        new = Booking(booking_id, customer.user_id, pickup, destination, date, time,
                      distance_km=distance_km)
        new.confirm_booking()
        start = new.start_datetime()
        end = start + timedelta(minutes=RIDE_DURATION_MINUTES)
        if ride.driver_id:
            candidate = Ride(ride.ride_id, ride.booking_id, ride.driver_id,
                             start, end, ride.status)
            self._check_driver_conflict(candidate)
        ride.start_time, ride.end_time = start, end
        ride.fare = calculate_fare(distance_km)
        self.bookings[booking_id] = new
        self._after_change()
        return new

    def cancel_booking(self, customer, booking_id):
        booking = self._own_booking(customer, booking_id)
        if not booking.is_active():
            raise ValueError("That booking is already cancelled.")
        ride = self.ride_for_booking(booking_id)
        if ride.status in (PICKUP, DROPPED, COMPLETED):
            raise ValueError("A ride that has started cannot be cancelled.")
        booking.status = Booking.CANCELLED
        ride.status = CANCELLED
        self._after_change()           # the driver is now free for waiting rides

    def end_ride(self, customer, ride_id):
        """Customer updates the ride status to completed so it can be paid.
        The ride must already have a driver who has accepted it."""
        ride = self._customer_ride(customer, ride_id)
        if ride.status in (REQUESTED, REJECTED):
            raise ValueError("No driver is on this ride yet, so it cannot be ended.")
        if ride.status not in (ASSIGNED, ACCEPTED, PICKUP, DROPPED):
            raise ValueError("This ride cannot be ended in its current status.")
        ride.status = COMPLETED
        self._after_change()
        return ride

    # ---------- customer: after the ride ----------

    def make_payment(self, customer, ride_id):
        ride = self._customer_ride(customer, ride_id)
        if ride.status != COMPLETED:
            raise ValueError("You can pay once the ride is completed.")
        if any(p.ride_id == ride_id for p in self.payments.values()):
            raise ValueError("This ride has already been paid.")
        payment = Payment.make_payment(self._next_id("P", self.payments),
                                       ride, customer.user_id)
        self.payments[payment.payment_id] = payment
        self.save()
        return payment

    def add_tip(self, customer, ride_id, amount):
        ride = self._customer_ride(customer, ride_id)
        payment = next((p for p in self.payments.values() if p.ride_id == ride_id), None)
        if payment is None:
            raise ValueError("Pay for the ride before adding a tip.")
        if any(t.ride_id == ride_id for t in self.tips.values()):
            raise ValueError("A tip has already been added for this ride.")
        if not isinstance(amount, int) or amount <= 0:
            raise ValueError("A tip must be a whole number above zero.")
        tip = Tip(self._next_id("T", self.tips), payment.payment_id,
                  ride_id, ride.driver_id, amount)
        self.tips[tip.tip_id] = tip
        self.save()
        return tip

    def rate_driver(self, customer, ride_id, score, review=""):
        ride = self._customer_ride(customer, ride_id)
        if ride.status != COMPLETED:
            raise ValueError("You can rate the driver once the ride is completed.")
        if any(r.ride_id == ride_id for r in self.ratings.values()):
            raise ValueError("You have already rated this ride.")
        rating = Rating(self._next_id("RT", self.ratings), ride_id,
                        ride.driver_id, score, review.replace("|", "/"))
        rating.validate()
        self.ratings[rating.rating_id] = rating
        self.save()
        return rating

    # ---------- driver ----------

    def driver_rides(self, driver):
        return sorted((r for r in self.rides.values()
                       if r.driver_id == driver.user_id and r.is_active()),
                      key=lambda r: r.start_time)

    def driver_action(self, driver, ride_id, action):
        """Run one driver step: accept_ride, reject_ride, pick_customer,
        drop_customer or update_ride_status."""
        ride = self.rides.get(ride_id)
        if ride is None:
            raise ValueError("Ride not found.")
        getattr(driver, action)(ride)
        if action == "reject_ride":
            self.save()                # do not hand it straight back; admin reassigns
        else:
            self._after_change()
        return ride

    def driver_tips(self, driver):
        return [t for t in self.tips.values() if t.driver_id == driver.user_id]

    def receive_tip(self, driver, tip_id):
        tip = self.tips.get(tip_id)
        if tip is None:
            raise ValueError("Tip not found.")
        driver.receive_tip(tip)
        self.save()
        return tip

    # ---------- administrator ----------

    def all_bookings(self):
        """Lists all bookings. Waiting rides are retried first."""
        if self.assign_waiting_rides():
            self.save()
        return sorted(self.bookings.values(), key=lambda b: b.start_datetime())

    def available_drivers(self):
        """Every registered driver, in ID order."""
        drivers = [u for u in self.users.values() if isinstance(u, Driver)]
        return sorted(drivers, key=lambda d: d.user_id)

    def assign_driver(self, ride_id, driver_id):
        """Admin assigns a driver to a new ride, or reassigns a rejected ride."""
        ride = self.rides.get(ride_id)
        if ride is None:
            raise ValueError("Ride not found.")
        if ride.status not in (REQUESTED, REJECTED):
            raise ValueError("Only a ride with no driver, or a rejected ride, can be assigned.")
        driver = self.users.get(driver_id)
        if not isinstance(driver, Driver):
            raise ValueError("Driver not found.")
        ride.driver_id = driver_id
        try:
            self._check_driver_conflict(ride)
        except ValueError:
            ride.driver_id = None
            raise
        ride.status = ASSIGNED
        self._after_change()
        return ride

    def all_payments(self):
        return list(self.payments.values())

    def all_ratings(self):
        return list(self.ratings.values())