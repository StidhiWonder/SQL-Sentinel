import argparse
import getpass
import logging
import os
import sys
import time
from pathlib import Path

from sql_sentinel import __version__
from sql_sentinel.models import ConnectionSettings
from sql_sentinel.paths import setup_logging
from sql_sentinel.providers import DemoProvider, ProviderError, SqlServerProvider
from sql_sentinel.reporting import export, to_json, to_text

LOG = logging.getLogger(__name__)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="SQL Sentinel — read-only diagnostics")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("gui", help="Open desktop interface")
    collect = sub.add_parser("collect", help="Collect diagnostics and optionally export")
    source = collect.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true")
    source.add_argument("--server")
    collect.add_argument("--database", default="master")
    collect.add_argument("--driver", default="ODBC Driver 18 for SQL Server")
    collect.add_argument("--username", default="")
    collect.add_argument("--trust-certificate", action="store_true")
    collect.add_argument("--timeout", type=int, default=8)
    collect.add_argument("--output", type=Path)
    collect.add_argument("--json", action="store_true", help="JSON on stdout")
    collect.add_argument("--count", type=int, default=1)
    collect.add_argument("--interval", type=int, default=30)
    args = parser.parse_args(argv)
    try:
        setup_logging()
        LOG.info("Command started: %s", args.command)
        if args.command == "gui":
            from sql_sentinel.gui import run
            run()
            return 0
        if args.count < 1 or args.interval < 5:
            raise ValueError("Count must be positive and interval at least 5 seconds.")
        if args.count > 1 and args.output:
            raise ValueError("Use stdout for repeated collection; --output is single-snapshot only.")
        if args.count > 1 and args.json:
            raise ValueError("Use a single snapshot for JSON output.")
        if args.demo:
            provider = DemoProvider()
        else:
            password = ""
            if args.username:
                password = os.environ.get("SQL_SENTINEL_PASSWORD") or getpass.getpass("SQL password: ")
            provider = SqlServerProvider(ConnectionSettings(args.server, args.database, args.driver,
                                                            args.username, password,
                                                            args.trust_certificate, args.timeout))
        partial = False
        for index in range(args.count):
            snapshot = provider.collect()
            partial |= snapshot.partial
            print(to_json(snapshot) if args.json else to_text(snapshot))
            if args.output:
                export(snapshot, args.output)
            if index + 1 < args.count:
                time.sleep(args.interval)
        return 2 if partial else 0
    except (ProviderError, ValueError, OSError, ImportError) as exc:
        LOG.error("Command failed: %s", type(exc).__name__)
        # Μην εμφανίζονται πλήρη μηνύματα λειτουργικού συστήματος με διαδρομές ή μυστικά.
        print(str(exc) if isinstance(exc, (ProviderError, ValueError)) else
              "Operation failed. Check dependencies, permissions and destination.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
