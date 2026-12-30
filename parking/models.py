from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from .validation import (
    DATETIME_FORMAT,
    ZERO,
    ParkingError,
    parse_datetime,
    parse_money,
    validate_frequent_number,
    validate_interval,
)


@dataclass
class ParkingStay:
    arrival: datetime
    frequent_number: str | None = None
    departure: datetime | None = None
    fee: Decimal | None = None
    payment: Decimal | None = None
    credits_used: Decimal | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "arrival": self.arrival.strftime(DATETIME_FORMAT),
            "frequent_number": self.frequent_number,
            "departure": self.departure.strftime(DATETIME_FORMAT) if self.departure else None,
            "fee": str(self.fee) if self.fee is not None else None,
            "payment": str(self.payment) if self.payment is not None else None,
            "credits_used": str(self.credits_used) if self.credits_used is not None else None,
        }

    @classmethod
    def from_dict(cls, data: object) -> "ParkingStay":
        keys = {"arrival", "frequent_number", "departure", "fee", "payment", "credits_used"}
        if not isinstance(data, dict) or set(data) != keys:
            raise ParkingError("Invalid stored parking stay.")
        stay = cls(
            arrival=parse_datetime(data["arrival"]),
            frequent_number=validate_frequent_number(data["frequent_number"]),
        )
        if data["departure"] is None:
            if any(data[key] is not None for key in ("fee", "payment", "credits_used")):
                raise ParkingError("An active stay cannot contain a completed payment.")
        else:
            stay.departure = parse_datetime(data["departure"])
            validate_interval(stay.arrival, stay.departure)
            stay.fee = parse_money(data["fee"])
            stay.payment = parse_money(data["payment"])
            stay.credits_used = parse_money(data["credits_used"])
            if stay.credits_used > stay.fee or stay.payment + stay.credits_used < stay.fee:
                raise ParkingError("A stored payment does not cover its parking fee.")
        return stay


@dataclass
class CarAccount:
    credit: Decimal = ZERO
    visits: list[ParkingStay] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {"credit": str(self.credit), "visits": [stay.to_dict() for stay in self.visits]}

    @classmethod
    def from_dict(cls, data: object) -> "CarAccount":
        if (
            not isinstance(data, dict)
            or set(data) != {"credit", "visits"}
            or not isinstance(data["visits"], list)
        ):
            raise ParkingError("Invalid stored car account.")
        visits = [ParkingStay.from_dict(visit) for visit in data["visits"]]
        for previous, current in zip(visits, visits[1:]):
            if previous.departure is None or current.arrival < previous.departure:
                raise ParkingError("Stored parking stays overlap.")
        return cls(credit=parse_money(data["credit"]), visits=visits)


@dataclass(frozen=True)
class ParkingBill:
    fee: Decimal
    credits_used: Decimal
    amount_due: Decimal
