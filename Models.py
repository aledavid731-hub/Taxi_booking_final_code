from datetime import datetime

DATE_FORMAT = "%Y-%m-%d %H:%M"
RIDE_DURATION_MINUTES = 60

# Money and fare settings (amounts are in NPR)
CURRENCY = "NPR"
BASE_FARE = 100.00       # charged for every ride
RATE_PER_KM = 40.00      # charged per kilometre
MAX_DISTANCE_KM = 500


def calculate_fare(distance_km):
    """Fare = base fare + rate per km x distance."""
    return round(BASE_FARE + RATE_PER_KM * distance_km, 2)


def money(amount):
    """Format an amount for display, for example NPR 500.00."""
    return f"{CURRENCY} {amount:,.2f}"


# Ride statuses in the order a ride normally moves through them.
REQUESTED = "requested"    # booking confirmed, no driver yet
ASSIGNED = "assigned"      # admin has assigned a driver
REJECTED = "rejected"      # driver rejected the ride, admin must reassign it
ACCEPTED = "accepted"      # driver has accepted the ride
PICKUP = "pickup"          # driver has picked up the customer
DROPPED = "dropped"        # driver has dropped off the customer
COMPLETED = "completed"    # ride finished: payment and feedback are allowed
CANCELLED = "cancelled"

ACTIVE_RIDE_STATUSES = (ASSIGNED, ACCEPTED, PICKUP, DROPPED)


class User:
    def __init__(self, user_id, name, email, password):
        self.user_id = user_id
        self.name = name
        self.email = email
        self.password = password

    def login(self, email, password):
        return self.email == email and self.password == password

    def role(self):
        return "user"


class Customer(User):
    def __init__(self, user_id, name, address, phone, email, password):
        super().__init__(user_id, name, email, password)
        self.address = address
        self.phone = phone

    def role(self):
        return "customer"


class Driver(User):
    def __init__(self, user_id, name, email, password, license_no=""):
        super().__init__(user_id, name, email, password)
        self.license_no = license_no

    def role(self):
        return "driver"

    def _check(self, ride, required_status):
        if ride.driver_id != self.user_id:
            raise ValueError("That ride is not assigned to you.")
        if ride.status != required_status:
            raise ValueError(f"This ride is '{ride.status}'. "
                             f"The action needs it to be '{required_status}'.")

    def accept_ride(self, ride):
        self._check(ride, ASSIGNED)
        ride.status = ACCEPTED

    def reject_ride(self, ride):
        self._check(ride, ASSIGNED)
        ride.driver_id = None          # the admin must reassign this ride
        ride.status = REJECTED

    def pick_customer(self, ride):
        self._check(ride, ACCEPTED)
        ride.status = PICKUP

    def drop_customer(self, ride):
        self._check(ride, PICKUP)
        ride.status = DROPPED

    def update_ride_status(self, ride):
        self._check(ride, DROPPED)
        ride.status = COMPLETED

    def receive_tip(self, tip):
        if tip.driver_id != self.user_id:
            raise ValueError("That tip is not for you.")
        tip.confirm_tip()


class Administrator(User):
    def role(self):
        return "admin"


class Booking:
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

    def __init__(self, booking_id, customer_id, pickup, destination, date, time,
                 status=CONFIRMED, distance_km=0.0):
        self.booking_id = booking_id
        self.customer_id = customer_id
        self.pickup = pickup
        self.destination = destination
        self.date = date            # YYYY-MM-DD (set automatically when booking)
        self.time = time            # HH:MM (set automatically when booking)
        self.status = status
        self.distance_km = distance_km

    def start_datetime(self):
        return datetime.strptime(f"{self.date} {self.time}", DATE_FORMAT)

    def validate(self):
        if not all([self.pickup, self.destination, self.date, self.time]):
            raise ValueError("Pickup and destination are required.")
        if self.pickup.lower() == self.destination.lower():
            raise ValueError("Pickup and destination must be different.")
        if not 0 < self.distance_km <= MAX_DISTANCE_KM:
            raise ValueError(f"Distance must be more than 0 and up to {MAX_DISTANCE_KM} km.")
        try:
            self.start_datetime()
        except ValueError:
            raise ValueError("Date must be YYYY-MM-DD and time must be HH:MM.")

    def confirm_booking(self):
        self.validate()
        self.status = Booking.CONFIRMED

    def is_active(self):
        return self.status == Booking.CONFIRMED


class Ride:
    def __init__(self, ride_id, booking_id, driver_id, start_time, end_time,
                 status=REQUESTED, fare=0.0):
        self.ride_id = ride_id
        self.booking_id = booking_id
        self.driver_id = driver_id
        self.start_time = start_time      # datetime
        self.end_time = end_time          # datetime
        self.status = status
        self.fare = fare                  # NPR, calculated from the distance

    def is_active(self):
        return self.status in ACTIVE_RIDE_STATUSES

    def overlaps(self, other):
        return self.start_time < other.end_time and other.start_time < self.end_time


class Payment:
    def __init__(self, payment_id, ride_id, customer_id, payment_amount):
        self.payment_id = payment_id
        self.ride_id = ride_id
        self.customer_id = customer_id
        self.payment_amount = payment_amount

    @classmethod
    def make_payment(cls, payment_id, ride, customer_id):
        return cls(payment_id, ride.ride_id, customer_id, ride.fare)


class Tip:
    def __init__(self, tip_id, payment_id, ride_id, driver_id, amount, received=False):
        self.tip_id = tip_id
        self.payment_id = payment_id
        self.ride_id = ride_id
        self.driver_id = driver_id
        self.amount = amount              # whole number of rupees
        self.received = received

    def confirm_tip(self):
        if self.received:
            raise ValueError("This tip has already been received.")
        self.received = True


class Rating:
    def __init__(self, rating_id, ride_id, driver_id, score, review=""):
        self.rating_id = rating_id
        self.ride_id = ride_id
        self.driver_id = driver_id
        self.score = score                # 1 to 5
        self.review = review

    def validate(self):
        if not isinstance(self.score, int) or not 1 <= self.score <= 5:
            raise ValueError("Score must be a whole number from 1 to 5.")