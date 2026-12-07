# Release acceptance — v1.1.0

## Baseline

- v1.0 Windows functional UAT: 12/12 PASS (user reported).
- v1.1 Python compilation, demo CLI/HTML and 29 automated tests: PASS in development container.
- v1.1 desktop dependencies and Ruff unavailable in development container; GUI and lint not independently verified.

## v1.1 Windows regression and UI checks

- [ ] Repeat all 12 v1.0 functional checks.
- [ ] Four cards show 4096 MB, 1 blocked row, 3 raw deadlocks and 1 missing backup record in demo.
- [ ] Refresh twice; chart shows 3 samples. Change chart metric.
- [ ] Databases tab: filter DemoERP, clear filter, sort by column; copy row with Ctrl+C.
- [ ] Ctrl+F focuses the active table filter. Verify selected tab remains after F5.
- [ ] Switch theme, resize to minimum and maximize; inspect text and scrollbar contrast.
- [ ] Export HTML with four metrics; verify complete report and JSON export.
- [ ] Verify icon and version 1.1.0.
- [ ] Run Ruff and pytest on Windows.

## Live SQL Server and release checks

- [ ] Connect to a disposable SQL Server 2019 or 2022 instance using integrated and SQL authentication; verify results with SSMS.
- [ ] Test denied permissions and verify PARTIAL, with no misleading zero values.
- [ ] Test a blocked request and independently compare wait/session values in SSMS.
- [ ] Test backup history against known non-copy-only backup records; do not infer backup file integrity.
- [ ] Test invalid credentials and certificate validation.
- [ ] Run build.ps1 and its out-of-folder smoke check.
- [ ] Test the packaged GUI and CLI on a separate clean Windows machine; verify live access after installing ODBC driver.
- [ ] Push to a repository and verify actual GitHub Actions results; workflows are supplied but have not run yet.
- [ ] Add synthetic-data GUI screenshots and a short demonstration video; choose a license before publishing.

No production data or live SQL Server was used for this release. No Windows executable is included.
