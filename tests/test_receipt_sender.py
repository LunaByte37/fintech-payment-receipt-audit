from decimal import Decimal

from src.receipt_sender import PaymentEvent, ReceiptResult, issue_receipt, risk_action


def test_high_risk_payment_stays_in_review_before_any_write():
    event = PaymentEvent("pay_7", "acct_9", "billing@example.org", Decimal("90.00"), "USD", 70)

    assert risk_action(event) == "review"

    class NoWriteClient:
        def post(self, path, body):
            raise AssertionError(f"unexpected write: {path} {body}")

    result = issue_receipt(event, NoWriteClient())
    assert result == ReceiptResult("review", None, None)
