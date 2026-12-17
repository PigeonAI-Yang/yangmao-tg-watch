"""Convert a local Telegram Desktop tdata folder into a telethon session.

Used for your own account backup and session migration: the desktop client
already holds your login keys locally, so this just re-encodes them as a
portable telethon ``*.session`` file. The output file is an account key -
keep it private and mode 0600.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys


async def extract(tdata: str, out: str) -> str:
    """Read *tdata* dir, write telethon session to *out*, return owner tag."""
    from opentele.td import TDesktop

    tdesk = TDesktop(tdata)
    client = await tdesk.ToTelethon(session=out)
    await client.connect()
    try:
        me = await client.get_me()
    finally:
        await client.disconnect()
    try:
        os.chmod(out, 0o600)
    except OSError:
        pass  # non-posix FS: permissions enforced by the FS itself
    tag = getattr(me, "username", None) or str(getattr(me, "id", "?"))
    return tag


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="tgw-extract",
        description="Convert Telegram Desktop tdata to a telethon session (own account backup).",
    )
    ap.add_argument("--tdata", required=True, help="path to the tdata folder")
    ap.add_argument("--out", required=True, help="output session file path")
    args = ap.parse_args(argv)

    tag = asyncio.run(extract(args.tdata, args.out))
    print(f"[ok] session written to {args.out} for account {tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
