import os
from datetime import datetime, timedelta

import pymysql

from Models import (Customer, Driver, Administrator, Booking, Ride, Payment,
                    Tip, Rating, DATE_FORMAT, RIDE_DURATION_MINUTES)

HOST = "localhost"
USER = "root"
PASSWORD = "David123"          # <-- your MySQL root password
DATABASE = "Taxi_booking_system"

# The 3 tables you see in DBeaver. Children are deleted before parents.
TABLES = ["payments_ratings", "bookings", "users"]

# Columns each table must have. If a table in the database has different
# columns (an old version of the app), it is renamed to a backup first.
EXPECTED_COLUMNS = {
    "users": ["user_id", "role", "name", "email", "password",
              "address", "phone", "license_no"],
    "bookings": ["booking_id", "customer_id", "pickup", "destination", "date", "time",
                 "distance_km", "booking_status", "ride_id", "driver_id",
                 "ride_status", "fare"],
    "payments_ratings": ["ride_id", "booking_id", "driver_id", "payment_id", "paid_amount",
                         "tip_id", "tip_amount", "tip_received", "rating_id", "score", "review"],
}

# (table name, CREATE statement), created in this order
SCHEMA = [
    ("users", """CREATE TABLE IF NOT EXISTS users (
        user_id    VARCHAR(20) PRIMARY KEY,
        role       VARCHAR(20) NOT NULL,
        name       VARCHAR(100) NOT NULL,
        email      VARCHAR(150) NOT NULL,
        password   VARCHAR(100) NOT NULL,
        address    VARCHAR(200) DEFAULT '',
        phone      VARCHAR(30) DEFAULT '',
        license_no VARCHAR(30) DEFAULT ''
    )"""),
    ("bookings", """CREATE TABLE IF NOT EXISTS bookings (
        booking_id     VARCHAR(20) PRIMARY KEY,
        customer_id    VARCHAR(20) NOT NULL,
        pickup         VARCHAR(200) NOT NULL,
        destination    VARCHAR(200) NOT NULL,
        date           VARCHAR(10) NOT NULL,
        time           VARCHAR(5) NOT NULL,
        distance_km    DECIMAL(6,2) NOT NULL,
        booking_status VARCHAR(20) NOT NULL,
        ride_id        VARCHAR(20) NOT NULL,
        driver_id      VARCHAR(20),
        ride_status    VARCHAR(20) NOT NULL,
        fare           DECIMAL(10,2) NOT NULL
    )"""),
    ("payments_ratings", """CREATE TABLE IF NOT EXISTS payments_ratings (
        ride_id      VARCHAR(20) PRIMARY KEY,
        booking_id   VARCHAR(20) NOT NULL,
        driver_id    VARCHAR(20),
        payment_id   VARCHAR(20),
        paid_amount  DECIMAL(10,2),
        tip_id       VARCHAR(20),
        tip_amount   INT,
        tip_received TINYINT NOT NULL DEFAULT 0,
        rating_id    VARCHAR(20),
        score        INT,
        review       TEXT
    )"""),
]


def _connect(database=None):
    return pymysql.connect(host=HOST, user=USER, password=PASSWORD,
                           database=database, autocommit=True,
                           charset="utf8mb4",
                           cursorclass=pymysql.cursors.DictCursor)


class Storage:
    def __init__(self, database=DATABASE, data_dir="data", reset=False):
        self.database = database
        self.data_dir = data_dir

        # Create the database if it does not exist.
        server = pymysql.connect(host=HOST, user=USER, password=PASSWORD, autocommit=True)
        with server.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`")
        server.close()

        self.conn = _connect(database)
        with self.conn.cursor() as cur:
            self._move_out_of_date_tables(cur)
            for _name, statement in SCHEMA:
                cur.execute(statement)
            if reset:
                for table in TABLES:
                    cur.execute(f"DELETE FROM {table}")
        self._import_users_file_if_empty()

    def close(self):
        self.conn.close()

    def _move_out_of_date_tables(self, cur):
        """If a table exists with different columns (from an older version),
        rename it to a backup so the correct table can be created."""
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        for table, expected in EXPECTED_COLUMNS.items():
            cur.execute("SELECT COLUMN_NAME AS col FROM information_schema.COLUMNS "
                        "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s",
                        (self.database, table))
            columns = sorted(row["col"] for row in cur.fetchall())
            if columns and columns != sorted(expected):
                backup = f"{table}_old_{stamp}"
                cur.execute(f"RENAME TABLE `{table}` TO `{backup}`")
                print(f"Table '{table}' had an old layout. It was renamed to '{backup}'.")

    def _import_users_file_if_empty(self):
        """First run only: copy drivers and admins from users.txt."""
        with self.conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM users")
            if cur.fetchone()["n"]:
                return
            path = os.path.join(self.data_dir, "users.txt")
            if not os.path.exists(path):
                return
            rows = []
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    p = (line.rstrip("\n").split("|") + [""] * 8)[:8]
                    if p[0] in ("customer", "driver", "admin"):
                        # file order: role, id, name, email, password, address, phone, licence
                        rows.append((p[1], p[0], p[2], p[3], p[4], p[5], p[6], p[7]))
            if rows:
                cur.executemany("INSERT INTO users VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", rows)

    def load_all(self):
        users, bookings, rides = {}, {}, {}
        payments, tips, ratings = {}, {}, {}
        with self.conn.cursor() as cur:
            cur.execute("SELECT * FROM users")
            for r in cur.fetchall():
                if r["role"] == "customer":
                    user = Customer(r["user_id"], r["name"], r["address"], r["phone"],
                                    r["email"], r["password"])
                elif r["role"] == "driver":
                    user = Driver(r["user_id"], r["name"], r["email"], r["password"],
                                  r["license_no"])
                else:
                    user = Administrator(r["user_id"], r["name"], r["email"], r["password"])
                users[user.user_id] = user

            # One bookings row holds the booking AND its ride.
            cur.execute("SELECT * FROM bookings")
            for r in cur.fetchall():
                bookings[r["booking_id"]] = Booking(
                    r["booking_id"], r["customer_id"], r["pickup"], r["destination"],
                    r["date"], r["time"], r["booking_status"], float(r["distance_km"]))
                start = datetime.strptime(f"{r['date']} {r['time']}", DATE_FORMAT)
                rides[r["ride_id"]] = Ride(
                    r["ride_id"], r["booking_id"], r["driver_id"] or None,
                    start, start + timedelta(minutes=RIDE_DURATION_MINUTES),
                    r["ride_status"], float(r["fare"]))

            # One payments_ratings row per ride holds payment, tip and rating.
            cur.execute("SELECT * FROM payments_ratings")
            for r in cur.fetchall():
                if r["payment_id"]:
                    customer_id = bookings[r["booking_id"]].customer_id
                    payments[r["payment_id"]] = Payment(
                        r["payment_id"], r["ride_id"], customer_id, float(r["paid_amount"]))
                if r["tip_id"]:
                    tips[r["tip_id"]] = Tip(r["tip_id"], r["payment_id"], r["ride_id"],
                                            r["driver_id"], int(r["tip_amount"]),
                                            bool(r["tip_received"]))
                if r["rating_id"]:
                    ratings[r["rating_id"]] = Rating(r["rating_id"], r["ride_id"],
                                                     r["driver_id"], int(r["score"]),
                                                     r["review"] or "")

        return users, bookings, rides, payments, tips, ratings

    def save_all(self, users, bookings, rides, payments, tips, ratings):
        """Write the whole state in one transaction: all or nothing."""
        cur = self.conn.cursor()
        self.conn.begin()
        try:
            for table in TABLES:
                cur.execute(f"DELETE FROM {table}")

            cur.executemany(
                "INSERT INTO users (user_id, role, name, email, password, address, phone, license_no) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                [(u.user_id, u.role(), u.name, u.email, u.password,
                  getattr(u, "address", ""), getattr(u, "phone", ""),
                  getattr(u, "license_no", "")) for u in users.values()])

            ride_of_booking = {r.booking_id: r for r in rides.values()}
            booking_rows = []
            for b in bookings.values():
                r = ride_of_booking.get(b.booking_id)
                if r is None:
                    continue
                booking_rows.append((b.booking_id, b.customer_id, b.pickup, b.destination,
                                     b.date, b.time, b.distance_km, b.status,
                                     r.ride_id, r.driver_id, r.status, r.fare))
            cur.executemany(
                "INSERT INTO bookings (booking_id, customer_id, pickup, destination, date, time, "
                "distance_km, booking_status, ride_id, driver_id, ride_status, fare) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", booking_rows)

            feedback = {}

            def slot(ride_id):
                if ride_id not in feedback:
                    feedback[ride_id] = {"payment_id": None, "paid_amount": None,
                                         "tip_id": None, "tip_amount": None, "tip_received": 0,
                                         "rating_id": None, "score": None, "review": None,
                                         "driver_id": None}
                return feedback[ride_id]

            for p in payments.values():
                slot(p.ride_id).update(payment_id=p.payment_id, paid_amount=p.payment_amount)
            for t in tips.values():
                slot(t.ride_id).update(tip_id=t.tip_id, tip_amount=t.amount,
                                       tip_received=1 if t.received else 0,
                                       driver_id=t.driver_id)
            for rt in ratings.values():
                slot(rt.ride_id).update(rating_id=rt.rating_id, score=rt.score,
                                        review=rt.review, driver_id=rt.driver_id)

            feedback_rows = []
            for ride_id, f in feedback.items():
                ride = rides.get(ride_id)
                if ride is None:
                    continue
                feedback_rows.append((ride_id, ride.booking_id, f["driver_id"] or ride.driver_id,
                                      f["payment_id"], f["paid_amount"], f["tip_id"],
                                      f["tip_amount"], f["tip_received"], f["rating_id"],
                                      f["score"], f["review"]))
            cur.executemany(
                "INSERT INTO payments_ratings (ride_id, booking_id, driver_id, payment_id, "
                "paid_amount, tip_id, tip_amount, tip_received, rating_id, score, review) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", feedback_rows)
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        finally:
            cur.close()