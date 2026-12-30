import json
import os
import tempfile
from pathlib import Path

from .models import CarAccount
from .validation import ParkingError, validate_car_identity


class JsonParkingStorage:
    def __init__(self, data_file: Path):
        self.data_file = Path(data_file)

    def load(self) -> dict[str, CarAccount]:
        try:
            text = self.data_file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}
        try:
            data = json.loads(text)
            if (
                not isinstance(data, dict)
                or set(data) != {"cars"}
                or not isinstance(data["cars"], dict)
            ):
                raise ParkingError("Invalid parking data format.")
            accounts = {}
            for identity, account in data["cars"].items():
                if validate_car_identity(identity) != identity:
                    raise ParkingError("Stored car identities must be normalized.")
                accounts[identity] = CarAccount.from_dict(account)
            return accounts
        except (json.JSONDecodeError, ParkingError) as error:
            raise ParkingError(f"Cannot load parking data from {self.data_file}: {error}") from error

    def save(self, accounts: dict[str, CarAccount]) -> None:
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        data = {"cars": {identity: account.to_dict() for identity, account in accounts.items()}}
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.data_file.parent,
                prefix=f".{self.data_file.name}.", suffix=".tmp", delete=False
            ) as output:
                temporary_path = Path(output.name)
                json.dump(data, output, indent=2)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            temporary_path.replace(self.data_file)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
