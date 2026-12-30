import re
from datetime import datetime
from decimal import Decimal, InvalidOperation


DATETIME_FORMAT = "%Y-%m-%d %H:%M"
CENT = Decimal("0.01")
ZERO = Decimal("0.00")


class ParkingError(ValueError):
    """Invalid customer input or inconsistent stored parking information."""


def validate_car_identity(value: object) -> str:
    if not isinstance(value, str):
        raise ParkingError("Car identity must be text.")
    identity = value.strip().upper()
    if re.fullmatch(r"[0-9]{2}[A-Z]-[0-9]{5}", identity) is None:
        raise ParkingError("Car identity must have the format 59C-12345.")
    return identity


def validate_frequent_number(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ParkingError("Frequent parking number must be text.")
    number = value.strip()
    if not number:
        return None
    if re.fullmatch(r"[0-9]{5}", number) is None:
        raise ParkingError("Frequent parking number must contain five digits.")
    weighted_sum = sum(int(digit) * weight for digit, weight in zip(number[:4], (5, 4, 3, 2)))
    check_digit = (11 - weighted_sum % 11) % 11
    if int(number[-1]) != check_digit:
        raise ParkingError("Frequent parking number has an invalid modulo-11 check digit.")
    return number


def parse_datetime(value: object) -> datetime:
    if not isinstance(value, str) or re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}", value
    ) is None:
        raise ParkingError("Time must have the format YYYY-MM-DD HH:MM.")
    try:
        return datetime.strptime(value, DATETIME_FORMAT)
    except ValueError as error:
        raise ParkingError(f"Invalid date or time: {value}.") from error


def parse_money(value: object) -> Decimal:
    if not isinstance(value, (str, Decimal)):
        raise ParkingError("Payment must be a decimal amount.")
    try:
        amount = Decimal(value)
        if not amount.is_finite() or amount < ZERO:
            raise ParkingError("Payment must be a finite, non-negative amount.")
        rounded = amount.quantize(CENT)
    except InvalidOperation as error:
        raise ParkingError("Invalid payment amount.") from error
    if amount != rounded:
        raise ParkingError("Payment cannot include fractions of a cent.")
    return rounded


def validate_time(value: datetime) -> None:
    if not isinstance(value, datetime) or value.tzinfo is not None:
        raise ParkingError("Use a local date and time without a timezone.")
    if value.second or value.microsecond:
        raise ParkingError("Parking times must have minute precision.")


def validate_interval(arrival: datetime, departure: datetime) -> None:
    validate_time(arrival)
    validate_time(departure)
    if departure <= arrival:
        raise ParkingError("Departure must be after arrival.")
