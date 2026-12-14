from boto3.dynamodb.conditions import Attr, Key

from common import connect, parse_args


def show(title, resp):
    print(f"\n=== {title}")
    print(f"    Count (returned): {resp['Count']}   ScannedCount (examined): {resp['ScannedCount']}")
    for i in resp["Items"]:
        print(f"    {i['txn_id']}  {i['merchant']:<18} Rs {int(i['amount_minor'])/100:>10,.2f}  {i['posted_at']}")


def main():
    tables = connect(parse_args())
    txns = tables["transactions"]

    # 1) All of one customer's transactions (sorted by timestamp automatically)
    show("Query: all of cust-001",
         txns.query(KeyConditionExpression=Key("customer_id").eq("cust-001")))

    # 2) Duplicate-detection window: +/- 10 min around txn-1002 (09:16:30)
    show("Query: cust-001 between 09:06:30 and 09:26:30 on Dec 1",
         txns.query(KeyConditionExpression=Key("customer_id").eq("cust-001")
                    & Key("sk").between("2026-12-01T09:06:30Z", "2026-12-01T09:26:30Z~")))

    # 3) Same answer as (1) but with Scan + filter: compare ScannedCount
    show("Scan + filter: cust-001",
         txns.scan(FilterExpression=Attr("customer_id").eq("cust-001")))

    # 4) One policy by key
    pol = tables["policies"].get_item(Key={"dispute_type": "duplicate_charge"})["Item"]
    print("\n=== GetItem policy: duplicate_charge ->", {k: str(v) for k, v in pol.items()})


if __name__ == "__main__":
    main()