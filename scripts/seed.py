from common import connect, parse_args


def txn(customer_id, txn_id, ts, merchant, amount_minor,
        delivery_status="NOT_APPLICABLE", expected_delivery_date=None,
        location="Hyderabad, IN", delivery_proof=None):
    item = {
        "customer_id": customer_id,
        "sk": f"{ts}#{txn_id}",
        "txn_id": txn_id,
        "posted_at": ts,
        "merchant": merchant,
        "amount_minor": amount_minor,
        "currency": "INR",
        "delivery_status": delivery_status,
        "expected_delivery_date": expected_delivery_date,
        "delivery_proof": delivery_proof,
        "location": location,
    }
    return {k: v for k, v in item.items() if v is not None}


TRANSACTIONS = [
    # cust-001: TRUE duplicate (1001 + 1002, 90 seconds apart, same merchant and amount)
    txn("cust-001", "txn-1001", "2026-12-01T09:15:00Z", "Coffee House", 45000),
    txn("cust-001", "txn-1002", "2026-12-01T09:16:30Z", "Coffee House", 45000),
    txn("cust-001", "txn-1003", "2026-11-20T14:02:00Z", "QuickKart Online", 129900,
        "DELIVERED", "2026-11-25"),
    txn("cust-001", "txn-1004", "2026-11-05T00:05:00Z", "StreamBox", 49900,
        location="Online, US"),

    # cust-002: item not received candidates
    txn("cust-002", "txn-2001", "2026-11-10T11:30:00Z", "GadgetWorld", 2499900,
        "NOT_DELIVERED", "2026-11-17"),
    txn("cust-002", "txn-2002", "2026-12-03T08:40:00Z", "Coffee House", 32000),
    txn("cust-002", "txn-2003", "2026-12-04T19:20:00Z", "QuickKart Online", 89900,
        "IN_TRANSIT", "2026-12-12"),

    # cust-003: suspicious (big amounts, high-risk merchant, 3 charges in 3 minutes at 3 AM)
    txn("cust-003", "txn-3001", "2026-12-02T03:12:00Z", "LuxeDeals Global", 1899900,
        location="Unknown, XX"),
    txn("cust-003", "txn-3002", "2026-12-02T03:14:00Z", "LuxeDeals Global", 1899900,
        location="Unknown, XX"),
    txn("cust-003", "txn-3003", "2026-12-02T03:15:00Z", "LuxeDeals Global", 1500000,
        location="Unknown, XX"),
    txn("cust-003", "txn-3004", "2026-11-28T10:00:00Z", "Coffee House", 28000),

    # cust-004: traps. A monthly subscription LOOKS like duplicates but is not.
    txn("cust-004", "txn-4001", "2026-09-15T16:45:00Z", "QuickKart Online", 54900,
        "DELIVERED", "2026-09-20"),
    txn("cust-004", "txn-4002", "2026-10-05T00:05:00Z", "StreamBox", 49900,
        location="Online, US"),
    txn("cust-004", "txn-4003", "2026-11-05T00:05:00Z", "StreamBox", 49900,
        location="Online, US"),
    txn("cust-004", "txn-4004", "2026-12-06T13:00:00Z", "GadgetWorld", 999900,
        "DELIVERED", "2026-12-10", delivery_proof="signed_by_customer"),

    # cust-005: near-misses that are NOT duplicates
    txn("cust-005", "txn-5001", "2026-12-08T10:00:00Z", "Coffee House", 45000),
    txn("cust-005", "txn-5002", "2026-12-08T10:03:00Z", "Coffee House", 52000),
    txn("cust-005", "txn-5003", "2026-12-08T10:04:00Z", "QuickKart Online", 45000,
        "DELIVERED", "2026-12-12"),
    txn("cust-005", "txn-5004", "2026-12-09T10:00:00Z", "Coffee House", 45000),

    # cust-006: delivered with proof (deny candidate)
    txn("cust-006", "txn-6001", "2026-12-10T12:00:00Z", "GadgetWorld", 650000,
        "DELIVERED", "2026-12-13", delivery_proof="signed_by_customer"),
]

POLICIES = [
    {"dispute_type": "duplicate_charge", "version": 1, "window_minutes": 10,
     "summary": "Same customer, merchant and amount within the window: refund the later charge."},
    {"dispute_type": "item_not_received", "version": 1, "late_days_threshold": 5,
     "summary": "Not delivered and late beyond the threshold: approve. Delivered with proof: deny. Unclear: escalate."},
    {"dispute_type": "suspicious_transaction", "version": 1,
     "large_amount_minor": 1000000, "burst_count": 3, "burst_minutes": 10,
     "summary": "Large amount, unusual location or burst of charges: escalate to a human."},
]


def main():
    tables = connect(parse_args())

    with tables["transactions"].batch_writer() as batch:
        for item in TRANSACTIONS:
            batch.put_item(Item=item)

    with tables["policies"].batch_writer() as batch:
        for item in POLICIES:
            batch.put_item(Item=item)

    print(f"Seeded {len(TRANSACTIONS)} transactions and {len(POLICIES)} policies.")


if __name__ == "__main__":
    main()