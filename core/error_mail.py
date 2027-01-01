"""An email when the live site fails (a 500), so we hear before a captain tells us.

Only what failed and where: no form data, cookies or names. The same failure is mailed at most
once every 15 minutes from each server instance.
"""

from __future__ import annotations

import logging
import time

from django.conf import settings
from django.core.mail import send_mail

EVERY = 15 * 60  # seconds


class MailErrors(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.ERROR)
        self.sent: dict[str, float] = {}

    def emit(self, record: logging.LogRecord) -> None:
        if not (settings.SEND_ALERTS and settings.ALERT_EMAILS and record.exc_info):
            return
        kind, _, trace = record.exc_info
        while trace is not None and trace.tb_next is not None:
            trace = trace.tb_next
        where = f"{trace.tb_frame.f_code.co_filename}:{trace.tb_lineno}" if trace else "?"
        what = f"{kind.__name__} at {where}"
        now = time.monotonic()
        if now - self.sent.get(what, -EVERY) < EVERY:
            return
        self.sent[what] = now
        try:
            send_mail(
                f"Qlutch error: {kind.__name__}"[:120],
                f"{record.getMessage()}\n\n{self.format(record)}",
                None,
                settings.ALERT_EMAILS,
                fail_silently=True,
            )
        except Exception:  # an alert must never break the page it is about
            self.handleError(record)
