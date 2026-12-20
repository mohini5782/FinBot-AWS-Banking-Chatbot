import json, os, boto3
sns = boto3.client('sns')
ddb = boto3.resource('dynamodb')

TOPIC_ARN = os.environ.get('SNS_TOPIC_ARN')
DDB_TABLE = os.environ.get('DDB_TABLE', 'ChatbotData')

def lambda_handler(event, context):
    table = ddb.Table(DDB_TABLE)
    for record in event.get('Records', []):
        body = record.get('body') or "{}"
        try:
            msg = json.loads(body)
        except:
            msg = {"raw": body}


        text = f"Processed request:\n{json.dumps(msg, indent=2)}"
        if TOPIC_ARN:
            sns.publish(TopicArn=TOPIC_ARN, Message=text)

    return {"statusCode": 200, "body": "OK"}
