"""Daily digest generator - reads watch.db, prints a markdown report.

CLI: tgw-report [hours]
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("TGW_DB", os.path.join(BASE, "watch.db"))

SPAM = re.compile(
    r"(usdt|搬砖|取现|水房|车队|资金盘|刷单|精聊|一手|源头|公户|私户|国际户|代付|卡接|日赚|月入|无押|无本|关注吃瓜频道|bp888|bx561|ETH|BNB|质押|交易所|矿池|钱包|充值码|代开|发票|六合彩|内部|内幕|内幕消息|跑分|狗推)",
    re.IGNORECASE,
)

BOT_SENDERS = ("linux_do_channel", "BinanceTradingNewsBot")


def report(hours: int = 24, db: str = DB) -> str:
    con = sqlite3.connect(db)
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    out = [f"# TG 群日报（近{hours}h）\n"]
    for chat, n in con.execute(
        "SELECT chat_title,COUNT(*) FROM msgs WHERE ts>=? GROUP BY chat_title",
        (cutoff,),
    ):
        out.append(f"## {chat} — {n} 条")
    out.append("\n## 告警命中（机制/行情信号）\n")
    seen: set[str] = set()
    for chat, sender, ts, text in con.execute(
        "SELECT chat_title,sender,ts,text FROM msgs WHERE alert=1 AND ts>=? ORDER BY ts DESC",
        (cutoff,),
    ):
        if SPAM.search(text):
            continue
        key = text[:60]
        if key in seen:
            continue
        seen.add(key)
        out.append(f"- **[{chat}]** `{ts[5:16]}` {sender}: {text[:300]}")
    out.append("\n## 值得看的人工帖（非机器人）\n")
    q = (
        "SELECT chat_title,sender,ts,text FROM msgs WHERE alert=0 AND ts>=? "
        "AND LENGTH(text)>30 ORDER BY ts DESC LIMIT 40"
    )
    placeholders = ",".join("?" for _ in BOT_SENDERS)
    q = q.replace("AND LENGTH", f"AND sender NOT IN ({placeholders}) AND LENGTH")
    for chat, sender, ts, text in con.execute(q, (cutoff, *BOT_SENDERS)):
        if SPAM.search(text):
            continue
        key = text[:60]
        if key in seen:
            continue
        seen.add(key)
        out.append(f"- [{chat}] `{ts[5:16]}` {sender}: {text[:220]}")
    con.close()
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    h = int(argv[0]) if argv else 24
    print(report(h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
