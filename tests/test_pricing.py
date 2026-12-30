import unittest
from datetime import datetime, timezone
from decimal import Decimal

from parking.pricing import ParkingCalculator
from parking.validation import ParkingError, parse_datetime


class ParkingCalculatorTests(unittest.TestCase):
    def price(self, arrival, departure, frequent=False):
        return ParkingCalculator.calculate(
            parse_datetime(arrival), parse_datetime(departure), frequent
        )

    def test_both_pdf_sample_totals(self):
        for frequent, expected in ((False, "347.00"), (True, "262.30")):
            with self.subTest(frequent=frequent):
                self.assertEqual(
                    self.price("2023-11-10 08:00", "2023-11-12 19:30", frequent),
                    Decimal(expected),
                )

    def test_correct_discounted_daily_subtotals(self):
        cases = (
            ("2023-11-10 08:00", "2023-11-11 00:00", "161.50"),
            ("2023-11-11 00:00", "2023-11-12 00:00", "65.30"),
            ("2023-11-12 00:00", "2023-11-12 19:30", "35.50"),
        )
        for arrival, departure, expected in cases:
            with self.subTest(day=arrival):
                self.assertEqual(self.price(arrival, departure, True), Decimal(expected))

    def test_daytime_limits_and_double_price_for_excess_hours(self):
        cases = (
            ("2023-11-13", "10:00", "20.00"),
            ("2023-11-13", "11:00", "40.00"),
            ("2023-11-13", "17:00", "160.00"),
            ("2023-11-11", "12:00", "12.00"),
            ("2023-11-11", "13:00", "18.00"),
            ("2023-11-11", "17:00", "42.00"),
            ("2023-11-12", "16:00", "16.00"),
            ("2023-11-12", "17:00", "20.00"),
        )
        for day, departure, expected in cases:
            with self.subTest(day=day, departure=departure):
                self.assertEqual(
                    self.price(f"{day} 08:00", f"{day} {departure}"), Decimal(expected)
                )

    def test_started_hours_and_exact_tariff_boundaries(self):
        cases = (
            ("2023-11-10 17:00", "2023-11-10 19:30", False, "15.00"),
            ("2023-11-10 16:30", "2023-11-10 17:30", False, "15.00"),
            ("2023-11-10 16:30", "2023-11-10 17:30", True, "11.50"),
            ("2023-11-10 23:00", "2023-11-11 00:00", False, "5.00"),
            ("2023-11-10 23:59", "2023-11-11 00:01", False, "25.00"),
            ("2023-11-10 23:59", "2023-11-11 00:01", True, "12.50"),
            ("2023-11-11 00:00", "2023-11-11 08:00", False, "20.00"),
            ("2023-11-11 07:59", "2023-11-11 08:00", True, "10.00"),
            ("2023-11-11 07:59", "2023-11-11 08:01", True, "12.70"),
            ("2023-11-13 09:00", "2023-11-13 11:01", False, "40.00"),
        )
        for arrival, departure, frequent, expected in cases:
            with self.subTest(arrival=arrival, departure=departure, frequent=frequent):
                self.assertEqual(
                    self.price(arrival, departure, frequent), Decimal(expected)
                )

    def test_daytime_allowance_resets_on_each_date(self):
        self.assertEqual(
            self.price("2023-11-13 08:00", "2023-11-15 08:00"),
            Decimal("430.00"),
        )

    def test_invalid_time_intervals(self):
        arrival = parse_datetime("2023-11-10 08:00")
        for departure in (
            arrival,
            parse_datetime("2023-11-09 08:00"),
            datetime(2023, 11, 10, 9, tzinfo=timezone.utc),
            datetime(2023, 11, 10, 9, 0, 1),
        ):
            with self.subTest(departure=departure):
                with self.assertRaises(ParkingError):
                    ParkingCalculator.calculate(arrival, departure)
