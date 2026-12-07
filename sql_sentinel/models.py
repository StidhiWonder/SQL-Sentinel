from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class ConnectionSettings:
    server: str
    database: str = "master"
    driver: str = "ODBC Driver 18 for SQL Server"
    username: str = ""
    password: str = field(default="", repr=False, compare=False)
    trust_certificate: bool = False
    timeout: int = 8

    def __post_init__(self):
        if not self.server.strip() or not self.database.strip() or not self.driver.strip():
            raise ValueError("Server, database and driver are required.")
        if not 1 <= self.timeout <= 60:
            raise ValueError("Timeout must be between 1 and 60 seconds.")
        if self.username and not self.password:
            raise ValueError("SQL authentication requires a password.")
        if self.password and not self.username:
            raise ValueError("A password requires a username.")
        if any("\x00" in s for s in (self.server, self.database, self.driver,
                                      self.username, self.password)):
            raise ValueError("Invalid null character in connection settings.")

    def connection_string(self) -> str:
        # Η οριοθέτηση αποτρέπει την εισαγωγή πρόσθετων παραμέτρων ODBC.
        def quote(value: str) -> str:
            return "{" + value.replace("}", "}}") + "}"

        parts = [f"DRIVER={quote(self.driver)}", f"SERVER={quote(self.server)}",
                 f"DATABASE={quote(self.database)}", "Encrypt=yes",
                 f"TrustServerCertificate={'yes' if self.trust_certificate else 'no'}",
                 "APP=SQL Sentinel"]
        if self.username:
            parts.extend([f"UID={quote(self.username)}", f"PWD={quote(self.password)}"])
        else:
            parts.append("Trusted_Connection=yes")
        return ";".join(parts) + ";"


@dataclass(frozen=True)
class Section:
    key: str
    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[Any, ...], ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class Snapshot:
    source: str
    demo: bool
    sections: tuple[Section, ...]
    captured_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @property
    def partial(self) -> bool:
        return any(section.error is not None for section in self.sections)
