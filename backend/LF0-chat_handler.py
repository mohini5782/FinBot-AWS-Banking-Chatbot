import json, uuid, boto3, os


BOT_ID = os.environ["BOT_ID"]
ALIAS_ID = os.environ["ALIAS_ID"]
LOCALE_ID = os.getenv("LOCALE_ID", "en_US")

lex = boto3.client('lexv2-runtime')

def lambda_handler(event, context):
    body = json.loads(event.get('body') or '{}')
    user_text = body.get('message','Hello')

    resp = lex.recognize_text(
        botId=BOT_ID,
        botAliasId=ALIAS_ID,
        localeId=LOCALE_ID,
        sessionId=str(uuid.uuid4()),
        text=user_text
    )


    messages = resp.get('messages') or []
    reply = messages[0]['content'] if messages else "Sorry, I didn't catch that."

    return {
  "statusCode": 200,
  "headers": {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "OPTIONS,POST"
  },
        "body": json.dumps({"response": reply})
    }
