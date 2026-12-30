"""Console parking system using only the Python standard library."""

import argparse
from datetime import datetime
from pathlib import Path

from .system import ParkingSystem
from .validation import ZERO, ParkingError, parse_datetime, parse_money, validate_car_identity


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-file", type=Path,
        default=Path(__file__).resolve().parent.parent / "parking_data.json",
        help="JSON storage file (default: parking_data.json beside parking_system.py)",
    )
    arguments = parser.parse_args(argv)
    try:
        system = ParkingSystem(arguments.data_file)
    except (ParkingError, OSError) as error:
        print(f"Error: {error}")
        return 1

    print("Console Parking System")
    while True:
        try:
            print("\n1. Park (in)\n2. Pickup (out)\n3. History\n4. Exit")
            option = input("Choose an option: ").strip().lower()
            if option in ("1", "park", "in"):
                identity = validate_car_identity(input("Car identity: "))
                arrival = parse_datetime(input("Arrival (YYYY-MM-DD HH:MM): ").strip())
                number = input("Frequent parking number (optional): ")
                system.park(identity, arrival, number)
                print(f"Car {identity} parked successfully.")
            elif option in ("2", "pickup", "out"):
                identity = validate_car_identity(input("Car identity: "))
                entered = input("Departure (YYYY-MM-DD HH:MM; blank = now): ").strip()
                departure = parse_datetime(entered) if entered else datetime.now().replace(
                    second=0, microsecond=0
                )
                bill = system.quote(identity, departure)
                print(f"Parking fee: ${bill.fee:.2f}")
                print(f"Credits applied: ${bill.credits_used:.2f}")
                print(f"Amount due: ${bill.amount_due:.2f}")
                payment = parse_money(input("Payment amount: $")) if bill.amount_due else ZERO
                system.pickup(identity, departure, payment)
                print(f"Pickup complete. Available credits: ${system.available_credit(identity):.2f}")
            elif option in ("3", "history"):
                identity = input("Car identity: ")
                print(f"History exported to {system.export_history(identity)}")
            elif option in ("4", "exit", "quit"):
                print("Goodbye!")
                return 0
            else:
                raise ParkingError("Choose park, pickup, history, or exit (1-4).")
        except (ParkingError, OSError) as error:
            print(f"Error: {error}")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            return 0
