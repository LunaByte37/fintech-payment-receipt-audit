"""Issue a payment receipt and an audit-friendly notification."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """An API envelope reported a rejected operation."""

    def __init__(self, error: Any, status: int):
        super().__init__(str(error))
        self.error = error
        self.status = status


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        for attempt in range(4):
            request = Request(
                self.base_url + path,
                data=payload,
                headers={
                    "Authorization": f"Bearer {self.key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as exc:
                status = exc.code
                raw = exc.read()
            except URLError as exc:
                if attempt == 3:
                    raise RuntimeError(f"transport failure: {exc.reason}") from exc
                time.sleep(2**attempt)
                continue

            if status == 429 and attempt < 3:
                time.sleep(2**attempt)
                continue
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                raise InfraiError(envelope.get("error"), status)
            return envelope
        raise RuntimeError("request retry limit reached")


@dataclass(frozen=True)
class PaymentEvent:
    payment_id: str
    patient_account: str
    recipient: str
    amount: Decimal
    currency: str
    risk_score: int


@dataclass(frozen=True)
class ReceiptResult:
    decision: str
    receipt: dict[str, Any] | None
    message_id: str | None


def risk_action(event: PaymentEvent) -> str:
    """Keep elevated-risk events in review and release ordinary payments."""
    return "review" if event.risk_score >= 70 else "issue"


def receipt_markdown(event: PaymentEvent) -> str:
    return (
        f"# Payment receipt\n\n"
        f"Payment: `{event.payment_id}`\n\n"
        f"Account: `{event.patient_account}`\n\n"
        f"Amount: `{event.amount:.2f} {event.currency}`\n\n"
        f"Recipient: `{event.recipient}`\n"
    )


def issue_receipt(event: PaymentEvent, client: InfraiClient) -> ReceiptResult:
    if risk_action(event) == "review":
        return ReceiptResult("review", None, None)

    receipt = client.post(
        "/pdf/generate",
        {"markdown": receipt_markdown(event), "page_size": "A4", "store": False},
    )
    notification = client.post(
        "/email/send",
        {
            "to": event.recipient,
            "subject": f"Receipt for payment {event.payment_id}",
            "body": f"Payment {event.payment_id} was received. The receipt is attached to this audit record.",
        },
    )
    return ReceiptResult("issued", receipt.get("data"), notification.get("data", {}).get("message_id"))


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    recipient = os.environ["INFRAI_DEMO_RECIPIENT"]
    event = PaymentEvent(
        payment_id="pay_demo_1001",
        patient_account="acct_demo_42",
        recipient=recipient,
        amount=Decimal("125.00"),
        currency="USD",
        risk_score=12,
    )
    result = issue_receipt(event, InfraiClient(key))
    print(json.dumps({"decision": result.decision, "message_id": result.message_id}, indent=2))


if __name__ == "__main__":
    main()
