"""Reading and writing the CSV files in the user folder."""
import csv
import os

from .session import SESSION_FIELDS


class Storage:
    def __init__(self, folder: str = "user"):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)

    def load_last_user(self) -> dict | None:
        """The last saved patient from user_data.csv, or None if nobody is known yet."""
        path = os.path.join(self.folder, "user_data.csv")
        if not os.path.isfile(path):
            return None
        with open(path, newline='', encoding="utf-8", errors="replace") as csvfile:
            rows = list(csv.DictReader(csvfile))
        return dict(rows[-1]) if rows else None

    def save_user(self, user_data: dict, fieldnames: list[str]):
        self._append_row("user_data.csv", fieldnames, user_data)

    def save_session(self, row: dict):
        self._append_row("session_results.csv", SESSION_FIELDS, row)

    def _append_row(self, filename: str, fieldnames: list[str], row: dict):
        path = os.path.join(self.folder, filename)
        file_exists = os.path.isfile(path)
        with open(path, 'a', newline='', encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            writer.writerow(row)