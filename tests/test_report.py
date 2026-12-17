from yangmao_tg_watch.report import report
from yangmao_tg_watch.watch import init_db


def test_report_empty_db(tmp_path):
    db = str(tmp_path / "watch.db")
    con = init_db(db)
    con.close()
    out = report(24, db=db)
    assert "日报" in out
