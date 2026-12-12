#!/usr/bin/env python3
"""Tavern-Hub server entry point."""

from __future__ import annotations

import argparse

from backend.app import create_server


def main() -> int:
    parser = argparse.ArgumentParser(description="Tavern-Hub AI Tavern & Callable 3D Memory Vault")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    parser.add_argument("--db", default=None, help="Path to SQLite database file")
    args = parser.parse_args()

    server = create_server(host=args.host, port=args.port, db_path=args.db)
    print(f"Tavern-Hub running at http://{args.host}:{args.port}/ (DB: {server.db.db_path})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Tavern-Hub...", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
