# SQL Sentinel — Portfolio Edition v1.1.0

**Read-only SQL Server diagnostics for developers and database support teams.**

SQL Sentinel is a Python desktop and command-line application that collects bounded diagnostic snapshots from SQL Server and exports self-contained HTML or JSON reports. A synthetic demo is available without SQL Server or third-party dependencies on the command line.

## Release validation

Validated on a local Windows 10 x64 lab with SQL Server 2025 Standard Developer Edition and Microsoft ODBC Driver 18. The project includes 29 automated tests; Windows Ruff checks, live diagnostics, controlled blocking/deadlocks, backup history, error recovery and packaged GUI/CLI acceptance passed during local testing. See the [acceptance record](docs/ACCEPTANCE.md) for scope and outstanding checks.

**Demo:** [Download or view the synthetic HTML report](docs/examples/demo-report.html). The report contains fictional database names and simulated metrics only.

## Features

| Diagnostic | Coverage |
|---|---|
| Instance overview | Version, edition, startup time |
| SQL process memory | Physical memory and low-memory flags |
| Databases | State, recovery model, compatibility level |
| Query diagnostics | Top 20 cached statement entries by average elapsed time, execution counts and average CPU time; no SQL text |
| Blocking | Up to 50 current blocked requests, blocker ID and wait time |
| Deadlocks | Raw cumulative performance counter (not a per-second rate or event graph) |
| Backups | Latest non-copy-only full backup in local `msdb`; not restore verification |
| Desktop | CustomTkinter, light/dark theme, keyboard shortcuts, worker thread, periodic refresh, latest 100 snapshots in memory, trend charts, sortable/filterable tables, diagnostic warning indicators |
| CLI | Demo/live, JSON stdout, repeated collection, exit codes |
| Reporting | Atomic HTML/JSON exports, escaped HTML, rotating local logs |

## Quick start (Windows / PowerShell)

Python 3.10+; Python 3.12 recommended. Open the repository in VS Code.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[gui,sql,dev]"
.\.venv\Scripts\python.exe -m sql_sentinel gui
```

The GUI opens in synthetic demo mode. No server is contacted until you explicitly connect.

### Zero-dependency demo

From the repository root, even before installing optional packages:

```powershell
python -m sql_sentinel collect --demo
python -m sql_sentinel collect --demo --output demo.html
python -m sql_sentinel collect --demo --json
```

### Live SQL Server

Install Microsoft ODBC Driver 18 for SQL Server on your machine separately. Use an authorized least-privilege monitoring identity on a test instance.

```powershell
python -m sql_sentinel collect --server 'localhost\SQL2022' --output diagnostics.html
python -m sql_sentinel collect --server 'localhost\SQL2022' --username monitor --json
python -m sql_sentinel collect --demo --count 3 --interval 5
```

The username option prompts for a password or reads `SQL_SENTINEL_PASSWORD` if set. Windows integrated authentication is used when no username is supplied. TLS certificate verification is enabled by default. `--trust-certificate` is a lab-only workaround, not a production recommendation.

Exit codes: `0` complete collection; `1` setup/connection/export failure; `2` partial diagnostic collection (available sections still exported); `130` interrupted. Argument syntax errors also use argparse's exit code `2`.

## Architecture

```mermaid
flowchart LR
    GUI[CustomTkinter GUI] --> P[Provider interface]
    CLI[CLI] --> P
    P --> D[DemoProvider]
    P --> S[SqlServerProvider]
    S --> O[ODBC / fixed SELECT queries]
    O --> DB[(SQL Server)]
    D --> M[Snapshot / Section models]
    S --> M
    M --> R[Reporting / JSON / HTML]
    GUI --> H[Bounded session history]
    GUI --> L[Rotating logs]
    CLI --> L
    S --> L
```

```text
sql_sentinel/    # Application modules
  models.py      # Settings and immutable snapshot data
  queries.py     # Fixed SQL diagnostics
  providers.py   # Real and synthetic data providers
  reporting.py   # Report serialization and atomic exports
  paths.py       # Resource paths and rotating logs
  cli.py         # CLI entry point
  gui.py         # Desktop interface
  dashboard.py   # Derived metrics and chart data
  widgets.py     # Reusable desktop components
  assets/        # Bundled branding resources
 tests/          # Automated tests with mocked ODBC
 docs/           # Greek manual and acceptance checklist
 .github/        # Cross-platform CI and Windows packaging workflow
 SQLSentinel.spec
 build.ps1
```

## Testing and packaging

```powershell
python -m pytest -q
python -m ruff check .
.\build.ps1
```

The build script creates an onedir Windows distribution in `dist/SQLSentinel` and runs the demo CLI from a copied temporary directory. Keep the entire distribution folder together. The native ODBC driver must be installed separately on machines using live SQL. The executable has a console so that the same binary supports CLI and GUI. Double-click to launch GUI, or invoke `SQLSentinel.exe collect --demo` from a terminal.

## Security and limitations

- Fixed read-only SELECT statements; no arbitrary SQL execution, writes, backups, restores, or session termination.
- SQL Server permissions still matter: diagnostic DMVs expose instance metadata; use authorized least-privilege accounts only. No raw SQL text or stored credentials. Reports may contain sensitive database names and session IDs.
- Snapshot timestamps are UTC; SQL Server startup and backup timestamps are server-local.
- Data is sampled; no continuous telemetry, persistent history, CPU utilization percentage or deadlock graph. Cached query statistics reset or disappear when plans are evicted. Row limits and permission filters can hide information. A complete snapshot is not a health certification.
- Backup history may be pruned, incomplete or located on another replica. No backup file is opened or verified.
- Designed for on-premises SQL Server. Live acceptance completed on SQL Server 2025 Standard Developer Edition; 2019/2022 compatibility is intended but not independently live-tested. Azure SQL Database is not supported. Successful SQL username/password authentication and trusted production TLS configuration have not been verified. A separate clean Windows machine test remains outstanding.
- No license has been assigned yet. Public visibility alone does not grant an open-source license.

## References

- [SQL Server query statistics and permissions](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-query-stats-transact-sql)
- [Performance counters](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-os-performance-counters-transact-sql)
- [SQL Server backup history](https://learn.microsoft.com/en-us/sql/relational-databases/backup-restore/backup-history-and-header-information-sql-server)

See [Greek user manual](docs/USER_MANUAL_EL.md) and [acceptance checklist](docs/ACCEPTANCE.md).

## Version 1.1 highlights

- Four overview metrics and clear demo/live/partial indicators.
- Session charts for memory, blocking and raw deadlock counter; unknown samples remain gaps.
- Sortable, filterable tables with row copying and retained selected tab on refresh.
- Redesigned HTML report with diagnostic metric cards.
- New application icon and dark/light palettes.
- 29 automated tests and Ruff checks passed on Windows. Local SQL Server 2025 and packaged GUI/CLI acceptance completed. GitHub Actions results are pending until the repository is pushed.
