import os

from yangmao_tg_watch.watch import ALERT_RE, SPAM_RE, init_db


def test_alert_regex_hits_signals():
    assert ALERT_RE.search("今晚席位调整，注意临期拼车车位")
    assert ALERT_RE.search("母号被封，封号潮来了")


def test_alert_regex_misses_normal_chat():
    assert not ALERT_RE.search("今天天气不错，晚上吃什么")


def test_spam_regex_filters_ad():
    assert SPAM_RE.search("USDT 搬砖 日赚千元 一手源头")
    assert not SPAM_RE.search("今晚席位调整，注意临期拼车车位")


def test_init_db_creates_schema(tmp_path):
    db = str(tmp_path / "watch.db")
    con = init_db(db)
    tables = {
        r[0]
        for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    assert {"msgs", "state"} <= tables
    con.execute(
        "INSERT INTO msgs(chat_id,chat_title,msg_id,sender,ts,text,alert) "
        "VALUES(1,'g',1,'u','2026-01-01T00:00:00','hello world',0)"
    )
    con.commit()
    assert os.path.exists(db)
    con.close()
