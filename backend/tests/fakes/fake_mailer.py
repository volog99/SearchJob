class FakeMailer:
    def __init__(self, fail: Exception | None = None) -> None:
        self.sent: list[dict] = []
        self.fail = fail

    def send(self, account, password, to, subject, body, attachments) -> None:  # type: ignore[no-untyped-def]
        if self.fail:
            raise self.fail
        self.sent.append({"to": to, "subject": subject, "body": body, "attachments": [a.filename for a in attachments]})
