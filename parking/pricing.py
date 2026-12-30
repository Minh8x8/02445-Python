from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_CEILING

from .validation import CENT, ZERO, validate_interval


DAY_RATES = (
    (2, Decimal("10.00")),
    (2, Decimal("10.00")),
    (2, Decimal("10.00")),
    (2, Decimal("10.00")),
    (2, Decimal("10.00")),
    (4, Decimal("3.00")),
    (8, Decimal("2.00")),
)


class ParkingCalculator:
    @staticmethod
    def calculate(
        arrival: datetime, departure: datetime, frequent_customer: bool = False
    ) -> Decimal:
        validate_interval(arrival, departure)
        total = ZERO
        current = arrival
        while current < departure:
            day = current.date()
            if current.time() < time(8):
                boundary = datetime.combine(day, time(8))
                segment_end = min(departure, boundary)
                charge = Decimal("20.00")
                discount = Decimal("0.50")
            else:
                if current.time() < time(17):
                    boundary = datetime.combine(day, time(17))
                    maximum, rate = DAY_RATES[current.weekday()]
                    discount = Decimal("0.90")
                else:
                    boundary = datetime.combine(day + timedelta(days=1), time())
                    maximum, rate = 7, Decimal("5.00")
                    discount = Decimal("0.50")
                segment_end = min(departure, boundary)
                hours, remainder = divmod(segment_end - current, timedelta(hours=1))
                hours += bool(remainder)
                charge = (min(hours, maximum) + 2 * max(hours - maximum, 0)) * rate
            total += charge * discount if frequent_customer else charge
            current = segment_end
        return total.quantize(CENT, rounding=ROUND_CEILING)
