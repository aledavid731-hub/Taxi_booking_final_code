import os
import shutil
import tempfile
import unittest

from system import TaxiBookingSystem
from Models import COMPLETED, REQUESTED, REJECTED, PICKUP, CANCELLED, calculate_fare

TEST_DB = "taxi_test"

SEED = """driver|D1|Dan Driver|dan@taxi.com|driver123|||DL-1001
driver|D2|Dana Driver|dana@taxi.com|driver456|||DL-1002
admin|A1|Alice Admin|admin@taxi.com|admin123|||
"""


class TaxiSystemTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        with open(os.path.join(self.tmp, "users.txt"), "w") as f:
            f.write(SEED)
        self.system = TaxiBookingSystem(database=TEST_DB, data_dir=self.tmp, reset=True)
        self.ann = self._customer()

    def tearDown(self):
        self.system.close()
        shutil.rmtree(self.tmp)

    def _customer(self, email="ann@mail.com"):
        return self.system.register_customer("Ann", "1 High St", "07700900000", email, "pass1")

    def _book(self, customer=None, date="2026-12-20", time="09:00", pickup="Kathmandu",
              destination="Pokhara", distance_km=5.0, auto_assign=False):
        """Book without auto-assign by default, so tests can assign drivers themselves."""
        customer = customer or self.ann
        return self.system.book_ride(customer, pickup, destination, date, time,
                                     distance_km, auto_assign=auto_assign)

    def _completed_ride(self, driver_id="D1", customer=None):
        """Book, assign, and run a ride all the way to completed."""
        _, ride = self._book(customer)
        self.system.assign_driver(ride.ride_id, driver_id)
        driver = self.system.users[driver_id]
        for action in ("accept_ride", "pick_customer", "drop_customer", "update_ride_status"):
            self.system.driver_action(driver, ride.ride_id, action)
        return ride

    # Registration and login

    def test_register_and_login(self):
        self.assertIsNotNone(self.system.login("ann@mail.com", "pass1", "customer"))

    def test_duplicate_email_rejected(self):
        with self.assertRaises(ValueError):
            self._customer()

    def test_wrong_password_and_role_rejected(self):
        self.assertIsNone(self.system.login("ann@mail.com", "wrong", "customer"))
        self.assertIsNone(self.system.login("dan@taxi.com", "driver123", "admin"))

    def test_driver_and_admin_login(self):
        self.assertIsNotNone(self.system.login("dan@taxi.com", "driver123", "driver"))
        self.assertIsNotNone(self.system.login("admin@taxi.com", "admin123", "admin"))

    def test_driver_has_licence_number(self):
        self.assertEqual(self.system.users["D1"].license_no, "DL-1001")

    # Booking and fare

    def test_book_ride_creates_booking_and_waiting_ride(self):
        booking, ride = self._book()
        self.assertEqual(booking.status, "confirmed")
        self.assertEqual(ride.status, REQUESTED)
        self.assertIsNone(ride.driver_id)
        self.assertEqual(ride.start_time.hour, 9)
        self.assertEqual(ride.end_time.hour, 10)

    def test_booking_auto_assigns_a_free_driver(self):
        _, ride = self._book(auto_assign=True)
        self.assertEqual(ride.status, "assigned")
        self.assertIn(ride.driver_id, ("D1", "D2"))

    def test_auto_assign_skips_a_busy_driver(self):
        _, first = self._book(time="09:00", auto_assign=True)
        _, second = self._book(time="09:30", auto_assign=True)
        self.assertNotEqual(first.driver_id, second.driver_id)
        self.assertEqual(second.status, "assigned")

    def test_auto_assign_leaves_ride_waiting_when_no_driver_is_free(self):
        _, first = self._book(time="09:00", auto_assign=True)
        _, second = self._book(time="09:30", auto_assign=True)
        _, third = self._book(time="09:15", auto_assign=True)
        self.assertEqual(third.status, REQUESTED)
        self.assertIsNone(third.driver_id)

    def test_end_ride_completes_an_assigned_ride_so_it_can_be_paid(self):
        _, ride = self._book(auto_assign=True)
        self.system.end_ride(self.ann, ride.ride_id)
        self.assertEqual(ride.status, COMPLETED)
        payment = self.system.make_payment(self.ann, ride.ride_id)
        self.assertEqual(payment.payment_amount, calculate_fare(5.0))

    def test_end_ride_refused_when_no_driver_assigned(self):
        _, ride = self._book()
        with self.assertRaises(ValueError):
            self.system.end_ride(self.ann, ride.ride_id)
        self.assertEqual(ride.status, REQUESTED)

    def test_invalid_booking_rejected(self):
        with self.assertRaises(ValueError):
            self._book(time="9am")
        with self.assertRaises(ValueError):
            self._book(destination="Kathmandu")  # same as pickup

    def test_fare_grows_with_distance(self):
        _, short = self._book(distance_km=2.0)
        _, long = self._book(time="13:00", distance_km=10.0)
        self.assertEqual(short.fare, calculate_fare(2.0))
        self.assertEqual(long.fare, calculate_fare(10.0))
        self.assertGreater(long.fare, short.fare)

    def test_distance_must_be_positive_and_within_limit(self):
        with self.assertRaises(ValueError):
            self._book(distance_km=0)
        with self.assertRaises(ValueError):
            self._book(distance_km=900)

    def test_update_booking_changes_times_and_fare(self):
        booking, ride = self._book()
        self.system.update_booking(self.ann, booking.booking_id, "Lalitpur (Patan)", "Bhaktapur",
                                   "2026-12-21", "10:30", 8.0)
        self.assertEqual(self.system.bookings[booking.booking_id].pickup, "Lalitpur (Patan)")
        self.assertEqual(ride.start_time.hour, 10)
        self.assertEqual(ride.fare, calculate_fare(8.0))

    def test_cancel_booking(self):
        booking, ride = self._book()
        self.system.cancel_booking(self.ann, booking.booking_id)
        self.assertEqual(ride.status, CANCELLED)
        self.assertEqual(self.system.customer_bookings(self.ann)[0].status, "cancelled")

    def test_customer_cannot_cancel_another_customers_booking(self):
        bob = self._customer("bob@mail.com")
        booking, _ = self._book()
        with self.assertRaises(ValueError):
            self.system.cancel_booking(bob, booking.booking_id)

    # Admin assignment and overlap

    def test_admin_assigns_driver(self):
        _, ride = self._book()
        self.system.assign_driver(ride.ride_id, "D1")
        self.assertEqual(ride.driver_id, "D1")
        self.assertEqual(ride.status, "assigned")

    def test_overlapping_ride_for_same_driver_rejected(self):
        _, first = self._book(time="09:00")
        _, second = self._book(time="09:30")
        self.system.assign_driver(first.ride_id, "D1")
        with self.assertRaises(ValueError):
            self.system.assign_driver(second.ride_id, "D1")
        self.assertIsNone(second.driver_id)

    def test_non_overlapping_rides_allowed(self):
        _, first = self._book(time="09:00")
        _, second = self._book(time="11:00")
        self.system.assign_driver(first.ride_id, "D1")
        self.system.assign_driver(second.ride_id, "D1")
        self.assertEqual(len(self.system.driver_rides(self.system.users["D1"])), 2)

    def test_update_that_creates_overlap_rejected(self):
        _, first = self._book(time="09:00")
        booking2, second = self._book(time="11:00")
        self.system.assign_driver(first.ride_id, "D1")
        self.system.assign_driver(second.ride_id, "D1")
        with self.assertRaises(ValueError):
            self.system.update_booking(self.ann, booking2.booking_id,
                                       "Kathmandu", "Pokhara", "2026-12-20", "09:15", 5.0)

    def test_driver_sees_only_own_rides(self):
        _, first = self._book(time="09:00")
        _, second = self._book(time="15:00")
        self.system.assign_driver(first.ride_id, "D1")
        self.system.assign_driver(second.ride_id, "D2")
        rides = self.system.driver_rides(self.system.users["D1"])
        self.assertEqual([r.ride_id for r in rides], [first.ride_id])

    # Driver steps

    def test_driver_accepts_picks_up_drops_and_completes(self):
        _, ride = self._book()
        self.system.assign_driver(ride.ride_id, "D1")
        driver = self.system.users["D1"]
        self.system.driver_action(driver, ride.ride_id, "accept_ride")
        self.system.driver_action(driver, ride.ride_id, "pick_customer")
        self.assertEqual(ride.status, PICKUP)
        self.system.driver_action(driver, ride.ride_id, "drop_customer")
        self.system.driver_action(driver, ride.ride_id, "update_ride_status")
        self.assertEqual(ride.status, COMPLETED)

    def test_driver_cannot_skip_steps(self):
        _, ride = self._book()
        self.system.assign_driver(ride.ride_id, "D1")
        with self.assertRaises(ValueError):
            self.system.driver_action(self.system.users["D1"], ride.ride_id, "pick_customer")

    def test_driver_rejects_ride_and_admin_reassigns(self):
        _, ride = self._book()
        self.system.assign_driver(ride.ride_id, "D1")
        self.system.driver_action(self.system.users["D1"], ride.ride_id, "reject_ride")
        self.assertEqual(ride.status, REJECTED)
        self.assertIsNone(ride.driver_id)
        self.system.assign_driver(ride.ride_id, "D2")
        self.assertEqual(ride.driver_id, "D2")

    def test_cancel_blocked_after_pickup(self):
        booking, ride = self._book()
        self.system.assign_driver(ride.ride_id, "D1")
        driver = self.system.users["D1"]
        self.system.driver_action(driver, ride.ride_id, "accept_ride")
        self.system.driver_action(driver, ride.ride_id, "pick_customer")
        with self.assertRaises(ValueError):
            self.system.cancel_booking(self.ann, booking.booking_id)

    # Payment, tip and rating

    def test_payment_only_after_completion(self):
        _, ride = self._book()
        with self.assertRaises(ValueError):
            self.system.make_payment(self.ann, ride.ride_id)

    def test_payment_recorded_once_at_calculated_fare(self):
        ride = self._completed_ride()
        payment = self.system.make_payment(self.ann, ride.ride_id)
        self.assertEqual(payment.payment_amount, calculate_fare(5.0))
        with self.assertRaises(ValueError):
            self.system.make_payment(self.ann, ride.ride_id)

    def test_tip_needs_payment_and_goes_to_driver(self):
        ride = self._completed_ride()
        with self.assertRaises(ValueError):
            self.system.add_tip(self.ann, ride.ride_id, 3)
        self.system.make_payment(self.ann, ride.ride_id)
        tip = self.system.add_tip(self.ann, ride.ride_id, 3)
        self.assertEqual(tip.driver_id, "D1")
        self.assertEqual(len(self.system.driver_tips(self.system.users["D1"])), 1)

    def test_tip_must_be_positive_whole_number(self):
        ride = self._completed_ride()
        self.system.make_payment(self.ann, ride.ride_id)
        with self.assertRaises(ValueError):
            self.system.add_tip(self.ann, ride.ride_id, 0)
        with self.assertRaises(ValueError):
            self.system.add_tip(self.ann, ride.ride_id, 2.5)

    def test_driver_confirms_tip_receipt(self):
        ride = self._completed_ride()
        self.system.make_payment(self.ann, ride.ride_id)
        tip = self.system.add_tip(self.ann, ride.ride_id, 5)
        self.system.receive_tip(self.system.users["D1"], tip.tip_id)
        self.assertTrue(tip.received)
        with self.assertRaises(ValueError):
            self.system.receive_tip(self.system.users["D1"], tip.tip_id)

    def test_rating_only_after_completion_and_once(self):
        _, ride = self._book()
        self.system.assign_driver(ride.ride_id, "D1")
        with self.assertRaises(ValueError):
            self.system.rate_driver(self.ann, ride.ride_id, 5)
        driver = self.system.users["D1"]
        for action in ("accept_ride", "pick_customer", "drop_customer", "update_ride_status"):
            self.system.driver_action(driver, ride.ride_id, action)
        rating = self.system.rate_driver(self.ann, ride.ride_id, 4, "Friendly")
        self.assertEqual(rating.driver_id, "D1")
        with self.assertRaises(ValueError):
            self.system.rate_driver(self.ann, ride.ride_id, 5)

    def test_rating_score_range(self):
        ride = self._completed_ride()
        with self.assertRaises(ValueError):
            self.system.rate_driver(self.ann, ride.ride_id, 6)

    def test_customer_cannot_pay_for_another_customers_ride(self):
        bob = self._customer("bob@mail.com")
        ride = self._completed_ride()
        with self.assertRaises(ValueError):
            self.system.make_payment(bob, ride.ride_id)

    # Persistence

    def test_data_reloads_after_restart(self):
        ride = self._completed_ride()
        self.system.make_payment(self.ann, ride.ride_id)
        self.system.rate_driver(self.ann, ride.ride_id, 5, "Great")
        self.system.save()

        reloaded = TaxiBookingSystem(database=TEST_DB, data_dir=self.tmp)
        self.addCleanup(reloaded.close)
        self.assertIsNotNone(reloaded.login("ann@mail.com", "pass1", "customer"))
        self.assertEqual(reloaded.rides[ride.ride_id].status, COMPLETED)
        self.assertEqual(reloaded.rides[ride.ride_id].fare, calculate_fare(5.0))
        self.assertEqual(reloaded.bookings[ride.booking_id].distance_km, 5.0)
        self.assertEqual(len(reloaded.payments), 1)
        self.assertEqual(reloaded.ratings["RT1"].review, "Great")


if __name__ == "__main__":
    unittest.main()