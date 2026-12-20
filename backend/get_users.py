import json
import os
import boto3

# DynamoDB setup
dynamodb = boto3.resource('dynamodb')
TABLE_NAME = os.environ.get('DDB_TABLE', 'ChatbotData')
table = dynamodb.Table(TABLE_NAME)

def lambda_handler(event, context):
    try:
        resp = table.scan()
        items = resp.get('Items', [])

        for u in items:
            if 'AccountBalance' in u:
                u['AccountBalance'] = f"${u['AccountBalance']}"
        return {
            "statusCode": 200,
            "headers": {
                "Access-Control-Allow-Origin": "*",
                "Content-Type": "application/json"
            },
            "body": json.dumps(items)
        }
    except Exception as e:
        print("Error:", str(e))
        return {
            "statusCode": 500,
            "headers": {"Access-Control-Allow-Origin": "*"},
            "body": json.dumps({"error": str(e)})
        }
