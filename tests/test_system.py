import io
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from parking.cli import main
from parking.system import ParkingSystem
from parking.validation import ParkingError, parse_datetime


class ParkingSystemTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.data_file = self.directory / "parking_data.json"
        self.system = ParkingSystem(self.data_file)

    def test_history_example_credit_reuse_and_restart_persistence(self):
        self.system.park("50A-12345", parse_datetime("2023-11-10 08:00"))
        self.system = ParkingSystem(self.data_file)
        first_departure = parse_datetime("2023-11-12 19:30")
        self.assertEqual(self.system.quote("50A-12345", first_departure).fee, Decimal("347.00"))
        self.system.pickup("50A-12345", first_departure, Decimal("400.00"))

        self.system = ParkingSystem(self.data_file)
        self.assertEqual(self.system.available_credit("50A-12345"), Decimal("53.00"))
        self.system.park("50A-12345", parse_datetime("2023-11-15 08:00"))
        second_departure = parse_datetime("2023-11-15 09:30")
        quote = self.system.quote("50A-12345", second_departure)
        self.assertEqual(quote.credits_used, Decimal("20.00"))
        self.assertEqual(quote.amount_due, Decimal("0.00"))
        self.system.pickup("50A-12345", second_departure, Decimal("0.00"))

        self.system = ParkingSystem(self.data_file)
        output = self.system.export_history("50A-12345")
        self.assertEqual(output.name, "50A-12345.txt")
        self.assertEqual(
            output.read_text(encoding="utf-8"),
            "Total payment: $367.00\n"
            "Available credits: $33.00\n"
            "Parked Dates:\n"
            "2023-11-10 08:00 - 2023-11-12 19:30 $347.00\n"
            "2023-11-15 08:00 - 2023-11-15 09:30 $20.00\n",
        )

    def test_discount_membership_is_persisted(self):
        self.system.park("50A-12345", parse_datetime("2023-11-10 08:00"), "12343")
        self.system = ParkingSystem(self.data_file)
        receipt = self.system.pickup(
            "50A-12345", parse_datetime("2023-11-12 19:30"), Decimal("300.00")
        )
        self.assertEqual(receipt.fee, Decimal("262.30"))
        self.assertEqual(self.system.available_credit("50A-12345"), Decimal("37.70"))

    def test_insufficient_payment_preserves_active_stay_and_existing_credit(self):
        self.system.park("50A-12345", parse_datetime("2023-11-13 08:00"))
        self.system.pickup("50A-12345", parse_datetime("2023-11-13 09:00"), Decimal("15.00"))
        self.system.park("50A-12345", parse_datetime("2023-11-13 10:00"))
        departure = parse_datetime("2023-11-13 11:00")
        with self.assertRaisesRegex(ParkingError, "Insufficient payment"):
            self.system.pickup("50A-12345", departure, Decimal("4.99"))
        self.system = ParkingSystem(self.data_file)
        self.assertEqual(self.system.available_credit("50A-12345"), Decimal("5.00"))
        self.assertEqual(self.system.quote("50A-12345", departure).amount_due, Decimal("5.00"))
        self.system.pickup("50A-12345", departure, Decimal("5.00"))
        self.assertEqual(self.system.available_credit("50A-12345"), Decimal("0.00"))

    def test_credit_belongs_to_one_car(self):
        self.system.park("50A-12345", parse_datetime("2023-11-13 08:00"))
        departure = parse_datetime("2023-11-13 09:00")
        self.system.pickup("50A-12345", departure, Decimal("15.00"))
        self.system.park("01E-00001", parse_datetime("2023-11-13 08:00"))
        self.assertEqual(self.system.quote("01E-00001", departure).amount_due, Decimal("10.00"))
        self.assertEqual(self.system.available_credit("50A-12345"), Decimal("5.00"))

    def test_unknown_duplicate_and_overlapping_visits_are_rejected(self):
        arrival = parse_datetime("2023-11-13 08:00")
        departure = parse_datetime("2023-11-13 09:00")
        with self.assertRaisesRegex(ParkingError, "No records"):
            self.system.quote("50A-12345", departure)
        with self.assertRaisesRegex(ParkingError, "No records"):
            self.system.export_history("50A-12345")
        self.system.park("50A-12345", arrival)
        with self.assertRaisesRegex(ParkingError, "already parked"):
            self.system.park("50A-12345", arrival)
        with self.assertRaisesRegex(ParkingError, "after arrival"):
            self.system.pickup("50A-12345", arrival, Decimal("10.00"))
        self.system.pickup("50A-12345", departure, Decimal("10.00"))
        with self.assertRaisesRegex(ParkingError, "not currently parked"):
            self.system.pickup("50A-12345", departure, Decimal("10.00"))
        with self.assertRaisesRegex(ParkingError, "previous departure"):
            self.system.park("50A-12345", arrival)

    def test_invalid_registration_does_not_create_storage(self):
        arrival = parse_datetime("2023-11-13 08:00")
        with self.assertRaises(ParkingError):
            self.system.park("invalid", arrival)
        with self.assertRaises(ParkingError):
            self.system.park("50A-12345", arrival, "12344")
        self.assertFalse(self.data_file.exists())

    def test_failed_save_preserves_the_original_file_and_in_memory_state(self):
        self.system.park("50A-12345", parse_datetime("2023-11-13 08:00"))
        original = self.data_file.read_bytes()
        departure = parse_datetime("2023-11-13 09:00")
        with patch.object(Path, "replace", side_effect=OSError("Disk unavailable")):
            with self.assertRaisesRegex(OSError, "Disk unavailable"):
                self.system.pickup("50A-12345", departure, Decimal("20.00"))
        self.assertEqual(self.data_file.read_bytes(), original)
        self.assertEqual(self.system.quote("50A-12345", departure).amount_due, Decimal("10.00"))
        self.assertEqual(self.system.available_credit("50A-12345"), Decimal("0.00"))
        self.assertEqual(list(self.directory.glob("*.tmp")), [])

    def test_corrupt_storage_is_reported_and_not_overwritten(self):
        invalid_files = (
            "{broken",
            "[]",
            '{"cars": {"50A-12345": {"credit": "NaN", "visits": []}}}',
            '{"cars": {"50A-12345": {"credit": "0.00", "visits": [{}]}}}',
        )
        for text in invalid_files:
            with self.subTest(data=text):
                self.data_file.write_text(text, encoding="utf-8")
                with self.assertRaisesRegex(ParkingError, "Cannot load parking data"):
                    ParkingSystem(self.data_file)
                self.assertEqual(self.data_file.read_text(encoding="utf-8"), text)

    def test_history_includes_an_active_stay_without_charging_it(self):
        self.system.park("50A-12345", parse_datetime("2023-11-13 08:00"))
        text = self.system.export_history("50A-12345").read_text(encoding="utf-8")
        self.assertIn("Total payment: $0.00", text)
        self.assertIn("2023-11-13 08:00 - still parked", text)
        self.assertEqual(
            self.system.quote("50A-12345", parse_datetime("2023-11-13 09:00")).fee,
            Decimal("10.00"),
        )

    def test_console_full_workflow_and_covered_payment(self):
        answers = [
            "invalid option",
            "1", "50A-12345", "2023-11-10 08:00", "",
            "2", "50A-12345", "2023-11-12 19:30", "400",
            "1", "50A-12345", "2023-11-15 08:00", "",
            "2", "50A-12345", "2023-11-15 09:30",
            "3", "50A-12345",
            "4",
        ]
        output = io.StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(output):
            status = main(["--data-file", str(self.data_file)])
        self.assertEqual(status, 0)
        self.assertIn("Error: Choose", output.getvalue())
        self.assertIn("Parking fee: $347.00", output.getvalue())
        self.assertIn("Available credits: $33.00", output.getvalue())
        self.assertIn("History exported to", output.getvalue())
        self.assertTrue((self.directory / "history" / "50A-12345.txt").is_file())

    def test_console_reports_storage_errors_before_requesting_input(self):
        self.data_file.write_text("{broken", encoding="utf-8")
        output = io.StringIO()
        with patch("builtins.input") as prompt, redirect_stdout(output):
            status = main(["--data-file", str(self.data_file)])
        self.assertEqual(status, 1)
        prompt.assert_not_called()
        self.assertIn("Cannot load parking data", output.getvalue())

    def test_console_finds_existing_default_data_after_module_move(self):
        self.system.park("50A-12345", parse_datetime("2023-11-13 08:00"))
        answers = ["2", "50A-12345", "2023-11-13 09:00", "10", "4"]
        output = io.StringIO()
        with (
            patch("parking.cli.__file__", str(self.directory / "parking" / "cli.py")),
            patch("builtins.input", side_effect=answers),
            redirect_stdout(output),
        ):
            status = main([])
        self.assertEqual(status, 0)
        self.assertIn("Pickup complete.", output.getvalue())
        reloaded = ParkingSystem(self.data_file)
        with self.assertRaisesRegex(ParkingError, "not currently parked"):
            reloaded.quote("50A-12345", parse_datetime("2023-11-13 09:00"))


if __name__ == "__main__":
    unittest.main()
