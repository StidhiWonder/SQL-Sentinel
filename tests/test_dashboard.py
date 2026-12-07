from dataclasses import replace
from decimal import Decimal

from sql_sentinel.dashboard import filter_rows, metrics, number, sorted_rows, trend
from sql_sentinel.models import Snapshot
from sql_sentinel.providers import DemoProvider
from sql_sentinel.reporting import to_html


def test_demo_metrics():
    m = {m.key: m for m in metrics(DemoProvider().collect())}
    assert [m[k].value for k in ('memory', 'blocking', 'deadlocks', 'backups')] == [4096, 1, 3, 1]
    assert m['blocking'].tone == 'warning'
    assert m['deadlocks'].tone == 'neutral'


def test_missing_sections():
    assert all(m.value is None for m in metrics(Snapshot('demo', True, ())))


def test_partial_metrics():
    snap = DemoProvider().collect()
    snap = replace(snap, sections=tuple(replace(s, error='denied') for s in snap.sections))
    assert all(m.value is None for m in metrics(snap))


def test_empty_blocking():
    snap = DemoProvider().collect()
    snap = replace(snap, sections=tuple(replace(s, rows=()) if s.key == 'blocking' else s for s in snap.sections))
    assert metrics(snap)[1].value == 0


def test_trend_gap():
    snap = DemoProvider().collect()
    assert trend([snap, replace(snap, sections=()), snap], 'memory') == [4096, None, 4096]


def test_filter():
    rows = [('DemoERP', 10), ('Other', 2)]
    assert filter_rows(rows, ' DEMO ') == [rows[0]]
    assert filter_rows(rows, '') == rows


def test_numeric_sort():
    rows = [(10,), (None,), (2,), (Decimal('1.5'),)]
    assert sorted_rows(rows, 0) == [rows[3], rows[2], rows[0], rows[1]]
    assert sorted_rows(rows, 0, True) == [rows[0], rows[2], rows[3], rows[1]]


def test_text_sort():
    assert sorted_rows([('z',), ('A',)], 0) == [('A',), ('z',)]


def test_number_invalid():
    assert all(number(v) is None for v in (None, float('nan'), 'bad', float('inf')))


def test_report_metrics():
    report = to_html(DemoProvider().collect())
    assert 'Missing backup records' in report and '4,096' in report
    assert 'metric warning' in report
