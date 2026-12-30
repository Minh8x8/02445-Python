# Console Parking System

A Python Fundamentals assignment solution using classes, functions, exceptions,
`datetime`, `Decimal`, tuples, dictionaries, lists, and JSON/text files.
Requires Python 3.10 or newer; no third-party packages are needed.

## Project structure

```text
02445-Python\
|-- parking_system.py       # Small application entry point
|-- parking\
|   |-- __init__.py
|   |-- cli.py              # Console menu and customer prompts
|   |-- system.py           # Parking, pickup, credits, and history
|   |-- pricing.py          # Tariffs, excess hours, and discounts
|   |-- models.py           # ParkingStay, CarAccount, and ParkingBill
|   |-- storage.py          # JSON loading and atomic file writes
|   `-- validation.py       # Input checks, parsing, and ParkingError
|-- tests\
|   |-- __init__.py
|   |-- test_pricing.py
|   |-- test_system.py
|   `-- test_validation.py
`-- README.md
```

The console calls `ParkingSystem`, which uses the pricing calculator, data
models, and JSON storage. Shared validation is reused across these modules.
The entry point contains no parking logic. Existing JSON files remain compatible,
and their default location is unchanged.

## Run

```powershell
python parking_system.py
```

Choose **Park**, **Pickup**, **History**, or **Exit** from the console menu.

- Car identities use the format `59C-12345` or `01E-00001`.
  Lowercase letters are converted to uppercase.
- Enter dates as `YYYY-MM-DD HH:MM`, for example `2023-11-10 08:00`.
- The frequent parking number is optional. Leave it blank for a regular customer.
- At pickup, enter the departure time, or leave it blank for the current local
  time to minute precision. Departure must be later than arrival.
- Existing credits are applied first. Enter a payment covering the remaining
  amount; overpayments become credit for the same car's next visit.
  No new payment is requested if credits cover the entire fee.
- History creates `history\<car_identity>.txt` with settled parking charges,
  available credits, and arrival/departure dates. An ongoing visit is marked
  `still parked`.

Parking, payment, and credit information survives application restarts in
`parking_data.json` beside the script. Money is stored as decimal strings.
Writes replace the data file atomically, and invalid data is reported rather
than silently discarded. Run one instance against a data file at a time.

To select a separate storage location:

```powershell
python parking_system.py --data-file .\my_data\parking.json
```

History files are created in a `history` directory beside the selected data file.

## Billing rules

Each visit is split at midnight, 08:00, and 17:00 on every date.

| Period | Day | Regular hours | Price |
| --- | --- | --- | --- |
| 08:00-17:00 | Monday-Friday | First 2 hours | $10/hour |
| 08:00-17:00 | Saturday | First 4 hours | $3/hour |
| 08:00-17:00 | Sunday | First 8 hours | $2/hour |
| 17:00-midnight | Every day | Until midnight | $5/hour |
| Midnight-08:00 | Every day | No hourly limit | $20 once per period |

- Each started hour is charged as a full hour within its pricing period, as in
  the PDF's 19:30 departure example. Daytime hours beyond the regular allowance
  cost double. The allowance resets for each new daytime period.
- Any positive stay during midnight-08:00 incurs that date's flat overnight fee.
  Leaving exactly at a boundary does not charge for the following period.
- Valid frequent customers receive 10% off daytime charges, including excess
  hours, and 50% off evening and overnight charges.
- The final fee is rounded upward to two decimal places using `Decimal`.
- Payments must be finite, non-negative amounts with no fractions of a cent.
- For four membership digits `a b c d`, the check digit is
  `(11 - (5*a + 4*b + 3*c + 2*d) % 11) % 11`.
  A result of 10 cannot be represented by one digit and is invalid.
  For `12343`, the weighted sum is 30 and the check digit is 3.
- To match the PDF's history example, **Total payment** means the sum of settled
  parking fees, not all cash tendered. Paying $400 for fees of $367 leaves $33
  credit and reports a total payment of $367.

## PDF examples

For arrival `2023-11-10 08:00` and departure `2023-11-12 19:30`:

| Customer | Friday | Saturday | Sunday | Total |
| --- | --- | --- | --- | --- |
| Regular | $195.00 | $97.00 | $55.00 | **$347.00** |
| Frequent number `12343` | $161.50 | $65.30 | $35.50 | **$262.30** |

The PDF's discounted Friday and Sunday subtotals contain arithmetic errors:
they should be $161.50 and $35.50, not $171.50 and $25.50.
Its final discounted total, $262.30, is correct.

## Tests

```powershell
python -m unittest -v
```

Tests cover both supplied totals, tariff boundaries, excess hours, discounts,
input validation, payments and credits, persistence, failed writes, history,
and the console workflow. Test data uses temporary directories.
