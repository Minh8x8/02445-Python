from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .models import CarAccount, ParkingBill, ParkingStay
from .pricing import ParkingCalculator
from .storage import JsonParkingStorage
from .validation import (
    DATETIME_FORMAT,
    ZERO,
    ParkingError,
    parse_money,
    validate_car_identity,
    validate_frequent_number,
    validate_time,
)


class ParkingSystem:
    def __init__(self, data_file: Path):
        self.data_file = Path(data_file)
        self._storage = JsonParkingStorage(self.data_file)
        self._accounts = self._storage.load()

    def _save(self, accounts: dict[str, CarAccount]) -> None:
        self._storage.save(accounts)
        self._accounts = accounts

    def _get_account(self, identity: str) -> CarAccount:
        identity = validate_car_identity(identity)
        if identity not in self._accounts:
            raise ParkingError(f"No records found for {identity}.")
        return self._accounts[identity]

    def _get_active_stay(self, identity: str) -> ParkingStay:
        account = self._get_account(identity)
        if not account.visits or account.visits[-1].departure is not None:
            raise ParkingError(f"Car {identity} is not currently parked.")
        return account.visits[-1]

    def available_credit(self, identity: str) -> Decimal:
        return self._get_account(identity).credit

    def park(
        self, identity: str, arrival: datetime, frequent_number: str | None = None
    ) -> None:
        identity = validate_car_identity(identity)
        validate_time(arrival)
        frequent_number = validate_frequent_number(frequent_number)
        account = self._accounts.get(identity, CarAccount())
        if account.visits:
            last_departure = account.visits[-1].departure
            if last_departure is None:
                raise ParkingError(f"Car {identity} is already parked.")
            if arrival < last_departure:
                raise ParkingError("Arrival cannot be before this car's previous departure.")
        updated = CarAccount(account.credit, account.visits + [ParkingStay(arrival, frequent_number)])
        self._save({**self._accounts, identity: updated})

    def quote(self, identity: str, departure: datetime) -> ParkingBill:
        stay = self._get_active_stay(identity)
        fee = ParkingCalculator.calculate(stay.arrival, departure, stay.frequent_number is not None)
        credits_used = min(self.available_credit(identity), fee)
        return ParkingBill(fee, credits_used, fee - credits_used)

    def pickup(self, identity: str, departure: datetime, payment: Decimal) -> ParkingBill:
        identity = validate_car_identity(identity)
        bill = self.quote(identity, departure)
        payment = parse_money(payment)
        if payment < bill.amount_due:
            raise ParkingError(f"Insufficient payment; at least ${bill.amount_due:.2f} is required.")
        account = self._get_account(identity)
        completed_stay = replace(
            account.visits[-1], departure=departure, fee=bill.fee,
            payment=payment, credits_used=bill.credits_used
        )
        updated = CarAccount(
            account.credit + payment - bill.fee, account.visits[:-1] + [completed_stay]
        )
        self._save({**self._accounts, identity: updated})
        return bill

    def export_history(self, identity: str, directory: Path | None = None) -> Path:
        identity = validate_car_identity(identity)
        account = self._get_account(identity)
        total = sum((stay.fee for stay in account.visits if stay.fee is not None), ZERO)
        lines = [
            f"Total payment: ${total:.2f}",
            f"Available credits: ${account.credit:.2f}",
            "Parked Dates:",
        ]
        for stay in account.visits:
            arrival = stay.arrival.strftime(DATETIME_FORMAT)
            if stay.departure is None:
                lines.append(f"{arrival} - still parked")
            else:
                lines.append(
                    f"{arrival} - {stay.departure.strftime(DATETIME_FORMAT)} ${stay.fee:.2f}"
                )
        directory = Path(directory) if directory is not None else self.data_file.parent / "history"
        directory.mkdir(parents=True, exist_ok=True)
        output = directory / f"{identity}.txt"
        output.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return output
