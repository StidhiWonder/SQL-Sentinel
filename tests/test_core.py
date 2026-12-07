import json
import sys
from types import SimpleNamespace

import pytest

from sql_sentinel.cli import main
from sql_sentinel.models import ConnectionSettings, Section, Snapshot
from sql_sentinel.providers import DemoProvider, ProviderError, SqlServerProvider
from sql_sentinel.queries import QUERIES
from sql_sentinel.reporting import export, to_html, to_json, to_text


@pytest.mark.parametrize("settings", [{"server": ""}, {"server": "x", "timeout": 0},
    {"server": "x", "username": "u"}, {"server": "x", "password": "p"},
    {"server": "x\x00"}])
def test_invalid_settings(settings):
    with pytest.raises(ValueError):
        ConnectionSettings(**settings)


def test_connection_string():
    s = ConnectionSettings("server;test", username="u", password="p};Encrypt=no")
    assert "SERVER={server;test}" in s.connection_string()
    assert "PWD={p}};Encrypt=no}" in s.connection_string()
    assert "Encrypt=yes;TrustServerCertificate=no" in s.connection_string()
    assert "p};Encrypt=no" not in repr(s)
    assert "Trusted_Connection=yes" in ConnectionSettings("x").connection_string()


def test_demo_schema():
    s = DemoProvider().collect()
    assert s.demo and not s.partial
    assert len(s.sections) == 7
    assert [section.key for section in s.sections] == [q.key for q in QUERIES]
    assert all(len(r) == len(sec.columns) for sec in s.sections for r in sec.rows)


def test_json():
    s = DemoProvider().collect()
    data = json.loads(to_json(s))
    assert data["demo"] is True
    assert data["sections"][-1]["rows"][-1][-1] is None


def test_html_escape():
    s = Snapshot("<script>", False, (Section("x", "<b>", ("<img>",), (("<script>alert(1)</script>",),)),))
    result = to_html(s)
    assert "<script>" not in result
    assert "&lt;script&gt;" in result
    assert "<img>" not in result


def test_partial():
    s = Snapshot("x", False, (Section("x", "X", ("x",), error="no permission"),))
    assert s.partial
    assert "PARTIAL" in to_text(s)
    assert "no permission" in to_html(s)


@pytest.mark.parametrize("suffix", [".html", ".json"])
def test_export(tmp_path, suffix):
    path = tmp_path / ("report" + suffix)
    export(DemoProvider().collect(), path)
    assert path.stat().st_size > 100
    assert len(list(tmp_path.iterdir())) == 1
    export(DemoProvider().collect(), path)
    assert len(list(tmp_path.iterdir())) == 1


def test_invalid_export(tmp_path):
    with pytest.raises(ValueError):
        export(DemoProvider().collect(), tmp_path / "x.exe")


def test_cli_demo(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    result = main(["collect", "--demo", "--json", "--output", str(tmp_path / "demo.json")])
    assert result == 0
    assert json.loads(capsys.readouterr().out)["demo"]
    assert (tmp_path / "SQLSentinel" / "sentinel.log").exists()


def test_cli_invalid_count(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert main(["collect", "--demo", "--count", "0"]) == 1


class FakeError(Exception):
    pass


class FakeCursor:
    def __init__(self, fails=False):
        self.fails = fails
        self.closed = False

    def execute(self, sql):
        assert sql.strip().upper().startswith("SELECT")
        if self.fails:
            raise FakeError("secret raw error")

    def fetchall(self):
        return []

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self):
        self.cursors = []
        self.closed = False

    def cursor(self):
        cursor = FakeCursor(len(self.cursors) == 2)
        self.cursors.append(cursor)
        return cursor

    def close(self):
        self.closed = True


def test_sql_partial_and_cleanup(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace(Error=FakeError,
        connect=lambda *args, **kwargs: connection))
    snapshot = SqlServerProvider(ConnectionSettings("localhost")).collect()
    assert snapshot.partial
    assert len(snapshot.sections) == 7
    assert snapshot.sections[2].error
    assert "secret" not in to_json(snapshot)
    assert connection.closed and all(c.closed for c in connection.cursors)


def test_sql_connection_error(monkeypatch):
    def fail(*args, **kwargs):
        raise FakeError("password=secret")
    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace(Error=FakeError, connect=fail))
    with pytest.raises(ProviderError) as error:
        SqlServerProvider(ConnectionSettings("localhost")).collect()
    assert "secret" not in str(error.value)


def test_query_read_only():
    for query in QUERIES:
        assert query.sql.strip().upper().startswith("SELECT")
        assert "dm_exec_sql_text" not in query.sql.lower()


def test_cli_partial(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(SqlServerProvider, "collect", lambda self: Snapshot("x", False,
        (Section("x", "X", (), error="denied"),)))
    assert main(["collect", "--server", "localhost"]) == 2
