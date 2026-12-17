"""Sweep watched Telegram group dialogs into SQLite.

Own-account aggregation: reads the dialogs your account already sees and
archives new messages into watch.db, flagging keyword hits (alerts) and
skipping spam by regex. A state table tracks last_msg_id per chat so each
sweep is incremental.

CLI: tgw-watch once|loop
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sqlite3
import sys
import time

from python_socks import ProxyType
from telethon import TelegramClient

BASE = os.path.dirname(os.path.abspath(__file__))
SESSION = os.environ.get("TGW_SESSION", os.path.join(BASE, "tg_session.session"))
DB = os.environ.get("TGW_DB", os.path.join(BASE, "watch.db"))
CONFIG = os.environ.get("TGW_CONFIG", os.path.join(BASE, "watch.json"))

# own app credentials; override via watch.json (api_id/api_hash/proxy)
DEFAULT_API_ID = 611335
DEFAULT_API_HASH = "d524b414d21f4d37f08684c1df41ac9c"
DEFAULT_PROXY = ("socks5", "127.0.0.1", 17890)

DEFAULT_WATCH = [
    "AI爱好者中文社区",
    "极搜🔥中文搜索🔥chatgpt",
    "LINUX DO Channel",
    "📰AI中文社区｜AI新闻聚合",
]

# keyword alert regex (zh)
ALERT_RE = re.compile(
    r"(临期|母号|子号|封号潮|清退|宽限|账单日|席位|48team|k12|额度重置|翻车|中转|号池|拼车|车位|5x|10x)",
    re.IGNORECASE,
)
SPAM_RE = re.compile(
    r"(usdt|搬砖|取现|水房|车队|资金盘|刷单|精聊|一手|源头|公户|私户|国际户|代付|卡接|日赚|月入|无押|无本|关注吃瓜频道|bp888|bx561)",
    re.IGNORECASE,
)


def init_db(db: str = DB) -> sqlite3.Connection:
    con = sqlite3.connect(db)
    con.execute(
        """CREATE TABLE IF NOT EXISTS msgs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER, chat_title TEXT, msg_id INTEGER, sender TEXT,
        ts TEXT, text TEXT, alert INTEGER DEFAULT 0,
        UNIQUE(chat_id, msg_id))"""
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS state(chat_id INTEGER PRIMARY KEY, last_msg_id INTEGER)"
    )
    con.commit()
    return con


def load_cfg(config: str = CONFIG) -> dict:
    if os.path.exists(config):
        with open(config, encoding="utf-8") as f:
            return json.load(f)
    return {
        "watch": DEFAULT_WATCH,
        "alert_regex": ALERT_RE.pattern,
        "max_per_chat": 300,
        "session": SESSION,
        "db": DB,
        "api_id": DEFAULT_API_ID,
        "api_hash": DEFAULT_API_HASH,
        "proxy": {"type": "socks5", "host": "127.0.0.1", "port": 17890},
    }


def make_client(cfg: dict) -> TelegramClient:
    prox = None
    p = cfg.get("proxy", {"type": DEFAULT_PROXY[0], "host": DEFAULT_PROXY[1], "port": DEFAULT_PROXY[2]})
    if p:
        ptype = {
            "socks5": ProxyType.SOCKS5,
            "socks4": ProxyType.SOCKS4,
            "http": ProxyType.HTTP,
        }[p.get("type", "socks5")]
        prox = (ptype, p["host"], int(p["port"]))
    return TelegramClient(
        cfg.get("session", SESSION),
        api_id=int(cfg.get("api_id", DEFAULT_API_ID)),
        api_hash=cfg.get("api_hash", DEFAULT_API_HASH),
        proxy=prox,
    )


async def sweep(cfg: dict | None = None) -> dict:
    cfg = cfg or load_cfg()
    db_path = cfg.get("db", DB)
    con = init_db(db_path)
    client = make_client(cfg)
    await client.connect()
    dialogs = {d.name: d for d in await client.get_dialogs(limit=300)}
    alert_re = re.compile(cfg["alert_regex"], re.IGNORECASE)
    stats = {"scanned": 0, "new": 0, "alerts": 0}
    for name in cfg["watch"]:
        d = dialogs.get(name)
        if not d:
            print(f"[skip] not found: {name}")
            continue
        stats["scanned"] += 1
        entity = d.entity
        last = con.execute(
            "SELECT last_msg_id FROM state WHERE chat_id=?", (entity.id,)
        ).fetchone()
        min_id = last[0] if last else 0
        count = 0
        try:
            async for m in client.iter_messages(
                entity, limit=cfg["max_per_chat"], min_id=min_id
            ):
                if not m.message or len(m.message) < 8:
                    continue
                alert = 0
                if alert_re.search(m.message) and not SPAM_RE.search(m.message):
                    alert = 1
                sender = ""
                if m.sender:
                    sender = (
                        getattr(m.sender, "username", None)
                        or getattr(m.sender, "first_name", None)
                        or ""
                    )
                try:
                    con.execute(
                        "INSERT OR IGNORE INTO msgs(chat_id,chat_title,msg_id,sender,ts,text,alert) VALUES(?,?,?,?,?,?,?)",
                        (
                            entity.id,
                            name,
                            m.id,
                            sender,
                            m.date.isoformat() if m.date else "",
                            m.message[:2000],
                            alert,
                        ),
                    )
                    count += 1
                    if alert:
                        stats["alerts"] += 1
                except sqlite3.Error:
                    pass
            stats["new"] += count
            top = await client.get_messages(entity, limit=1)
            if top:
                con.execute(
                    "INSERT OR REPLACE INTO state(chat_id,last_msg_id) VALUES(?,?)",
                    (entity.id, top[0].id),
                )
            print(f"[ok] {name}: +{count} new msgs")
        except Exception as e:  # noqa: BLE001 - per-chat failure shouldn't abort the sweep
            print(f"[err] {name}: {e}")
    con.commit()
    await client.disconnect()
    print(f"=== sweep done: {stats}")
    con.close()
    return stats


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    mode = argv[0] if argv else "once"
    cfg = load_cfg()
    if mode == "once":
        asyncio.run(sweep(cfg))
    else:
        interval = int(cfg.get("loop_interval", 900))
        while True:
            try:
                asyncio.run(sweep(cfg))
            except Exception as e:  # noqa: BLE001 - loop keeps running across transient failures
                print("sweep err", e)
            print(f"sleeping {interval}s...")
            time.sleep(interval)
    return 0


if __name__ == "__main__":
    sys.exit(main())
