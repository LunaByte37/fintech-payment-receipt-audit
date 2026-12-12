# Payment receipts with an audit trail

Run the service with one environment variable:

```bash
export INFRAI_API_KEY=your_key
export INFRAI_DEMO_RECIPIENT=authorized-test-recipient@example.com
python3 -m src.receipt_sender
```

The command models one payment event. A low-risk event goes to `pdf.generate`, then an audit notification goes to `email.send`. The same key and the same `https://api.infrai.cc/v1` base URL serve both capability groups. The client reads the response envelope before deciding whether the operation succeeded.

## The decision in code

`PaymentEvent` carries a payment identifier, account reference, recipient, amount, currency, and risk score. Scores at or above 70 stay in `review`; lower scores issue a receipt and send a notification. The receipt is Markdown submitted in the `markdown` field. The service leaves sender selection to the default account sender.

The one privacy detail worth keeping visible is the account reference: use a stable internal reference, not clinical content. The example prints only the decision and returned message identifier.

## Verify locally

The focused test checks the business boundary: a score of 70 must produce `review`, before either write call is made.

```bash
python3 -m pytest -q tests/test_receipt_sender.py
python3 -m py_compile src/receipt_sender.py
```

## Migration cutover

1. Run the service against a non-production payment fixture.
2. Compare generated receipt fields with the in-house receipt record.
3. Enable the new path for a small set of payment events and inspect notification IDs.
4. Move the remaining traffic after reconciliation.

Rollback is a configuration change: route new receipt work back to the incumbent writer, keep the event identifier, and reconcile any issued receipt before retrying. No private payment detail belongs in logs.

## Layout

`src/receipt_sender.py` contains the typed event, risk action, thin HTTP client, and executable command. `tests/test_receipt_sender.py` holds the focused decision test.

## Production notes: Fintech Payment Receipt Audit

Above is the happy path. The production checklist: The details below apply to Fintech Payment Receipt Audit.

**Account & key**

**Fintech Payment Receipt Audit:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Fintech Payment Receipt Audit: Email deliverability (required for real sending)**
- **Fintech Payment Receipt Audit:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Fintech Payment Receipt Audit:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Fintech Payment Receipt Audit:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.

**Fintech Payment Receipt Audit: PDF**
- **Fintech Payment Receipt Audit:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
