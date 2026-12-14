import argparse

import boto3


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stack", default="card-dispute-resolver-dev")
    parser.add_argument("--region", default="ap-south-1")
    parser.add_argument("--profile", default=None)
    return parser.parse_args()


def connect(args):
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    cfn = session.client("cloudformation")
    stack = cfn.describe_stacks(StackName=args.stack)["Stacks"][0]
    outputs = {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}
    ddb = session.resource("dynamodb")
    return {
        "disputes": ddb.Table(outputs["DisputesTableName"]),
        "transactions": ddb.Table(outputs["TransactionsTableName"]),
        "policies": ddb.Table(outputs["PoliciesTableName"]),
    }