import re
from pathlib import Path

from searchjob.jobs.sources.email_alert import SENDERS

TS = Path(__file__).parents[3] / "frontend" / "src" / "components" / "Sources" / "emailPortals.ts"


def test_every_portal_named_in_the_ui_is_recognised_by_the_parser() -> None:
    shown = set(re.findall(r'^\s+(\w+): "', TS.read_text(encoding="utf-8"), re.M))
    known = {portal for portal, _link, _id in SENDERS.values()}
    assert shown >= {"linkedin", "indeed", "randstad"}
    assert shown <= known
