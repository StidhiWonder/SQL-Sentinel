import logging
from datetime import datetime, timedelta
from typing import Protocol

from sql_sentinel.models import ConnectionSettings, Section, Snapshot
from sql_sentinel.queries import QUERIES

LOG = logging.getLogger(__name__)


class ProviderError(RuntimeError):
    """A sanitized connection or dependency error."""


class Provider(Protocol):
    def collect(self) -> Snapshot: ...


class DemoProvider:
    def collect(self) -> Snapshot:
        now = datetime.now().replace(microsecond=0)
        # Συνθετικά δεδομένα, χωρίς πρόσβαση σε πραγματική βάση.
        values = {
            "server": (("16.0.0000.0", "DEMO — Standard", now - timedelta(days=5)),),
            "memory": ((4096, 0, 0),),
            "databases": (("DemoERP", "ONLINE", "FULL", 160),
                          ("DemoReporting", "ONLINE", "SIMPLE", 160)),
            "queries": (("0x0123456789ABCDEF", 25, 850.2, 220.1),
                        ("0x1111222233334444", 180, 32.7, 9.1)),
            "blocking": ((55, 62, "LCK_M_S", 1200),),
            "deadlocks": (("_Total", 3),),
            "backups": (("DemoERP", now - timedelta(hours=4)), ("DemoReporting", None)),
        }
        LOG.info("Demo snapshot collected")
        return Snapshot("SYNTHETIC DEMO", True, tuple(
            Section(q.key, q.title, q.columns, values[q.key]) for q in QUERIES))


class SqlServerProvider:
    def __init__(self, settings: ConnectionSettings):
        self.settings = settings

    def collect(self) -> Snapshot:
        try:
            import pyodbc
        except ImportError:
            raise ProviderError("Install the SQL extra: pip install '.[sql]'.") from None
        try:
            connection = pyodbc.connect(self.settings.connection_string(),
                                        timeout=self.settings.timeout, autocommit=True)
        except pyodbc.Error:
            LOG.warning("SQL connection failed")
            raise ProviderError("Connection failed. Check server, driver, credentials and TLS.") from None
        sections = []
        try:
            connection.timeout = self.settings.timeout
            for query in QUERIES:
                cursor = None
                try:
                    cursor = connection.cursor()
                    cursor.execute(query.sql)
                    rows = tuple(tuple(row) for row in cursor.fetchall())
                    sections.append(Section(query.key, query.title, query.columns, rows))
                    LOG.info("Diagnostic %s completed: %d rows", query.key, len(rows))
                except pyodbc.Error:
                    # Δεν καταγράφονται μηνύματα οδηγού που μπορεί να περιέχουν ευαίσθητα στοιχεία.
                    LOG.warning("Diagnostic %s unavailable", query.key)
                    sections.append(Section(query.key, query.title, query.columns, error=
                                            "Unavailable: check permissions, timeout or server support."))
                finally:
                    if cursor is not None:
                        cursor.close()
        finally:
            connection.close()
        return Snapshot("SQL Server", False, tuple(sections))
