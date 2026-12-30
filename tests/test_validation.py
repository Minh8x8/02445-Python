import unittest
from decimal import Decimal

from parking.validation import (
    ParkingError,
    parse_datetime,
    parse_money,
    validate_car_identity,
    validate_frequent_number,
)


class InputValidationTests(unittest.TestCase):
    def test_car_identity_format_and_normalization(self):
        self.assertEqual(validate_car_identity(" 59c-12345 "), "59C-12345")
        self.assertEqual(validate_car_identity("01E-00001"), "01E-00001")
        for identity in ("1A-12345", "59CC-12345", "59C12345", "59C-1234", "../a", ""):
            with self.subTest(identity=identity):
                with self.assertRaises(ParkingError):
                    validate_car_identity(identity)

    def test_modulo_11_check_digits_and_optional_membership(self):
        for number in ("12343", "00000", "00019"):
            with self.subTest(number=number):
                self.assertEqual(validate_frequent_number(number), number)
        self.assertIsNone(validate_frequent_number(None))
        self.assertIsNone(validate_frequent_number(" "))
        for number in ("12344", "1234", "123456", "1234X", "00060", "\uff11\uff12\uff13\uff14\uff13"):
            with self.subTest(number=number):
                with self.assertRaises(ParkingError):
                    validate_frequent_number(number)

    def test_invalid_money_is_rejected(self):
        for amount in ("", "abc", "-0.01", "0.001", "NaN", "sNaN", "Infinity", "-Infinity"):
            with self.subTest(amount=amount):
                with self.assertRaises(ParkingError):
                    parse_money(amount)
        self.assertEqual(parse_money("50.46"), Decimal("50.46"))
        self.assertEqual(parse_money("100.5"), Decimal("100.50"))

    def test_datetime_requires_the_documented_format_and_real_dates(self):
        for value in ("2023-2-01 08:00", "2023-02-29 08:00", "2023-11-10 24:00", ""):
            with self.subTest(value=value):
                with self.assertRaises(ParkingError):
                    parse_datetime(value)
