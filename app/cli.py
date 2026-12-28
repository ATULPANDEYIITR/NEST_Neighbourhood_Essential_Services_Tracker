"""Operational commands for initializing, backing up, and serving NEST."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from wsgiref.simple_server import make_server

from app.api import create_app
from app.backup import backup_database
from app.config import Settings
from app.database import SQLiteDatabase
from app.static import StaticFiles


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nest", description="NEST operational command line")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("init-db", help="initialize the configured SQLite database")
    backup = subparsers.add_parser("backup", help="create a consistent SQLite backup")
    backup.add_argument("destination", help="destination file path")
    serve = subparsers.add_parser("serve", help="start the built-in development WSGI server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings.from_env()
    logging.basicConfig(level=settings.log_level)
    if args.command == "init-db":
        database = SQLiteDatabase(settings.database_path)
        database.close()
        print(f"Database initialized: {settings.database_path}")
        return 0
    if args.command == "backup":
        output = backup_database(settings.database_path, args.destination)
        print(f"Backup created: {output}")
        return 0
    if args.command == "serve":
        if not 1 <= args.port <= 65535:
            raise SystemExit("port must be between 1 and 65535")
        application = StaticFiles(
            create_app(settings), Path(__file__).resolve().parent.parent / "web"
        )
        with make_server(args.host, args.port, application) as server:
            print(f"NEST development server listening on http://{args.host}:{args.port}")
            server.serve_forever()
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
