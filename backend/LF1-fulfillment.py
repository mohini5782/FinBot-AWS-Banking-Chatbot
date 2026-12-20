import json, os, boto3, uuid
from datetime import datetime

# AWS clients
sqs = boto3.client('sqs')
location_client = boto3.client('location')
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table(os.getenv('DDB_TABLE', 'ChatbotData'))

# Env
SQS_URL = os.environ.get('SQS_URL')
if not SQS_URL:
    try:
        SQS_URL = sqs.get_queue_url(QueueName='ChatbotQueue')['QueueUrl']
    except Exception as e:
        print("⚠️ Could not resolve ChatbotQueue URL:", str(e))

PLACE_INDEX = os.environ.get('PLACE_INDEX', 'finbot-index')

# -------- Lex response helpers --------
def _lex_close(intent_name, text, state='Fulfilled'):
    return {
        "sessionState": {
            "dialogAction": {"type": "Close"},
            "intent": {"name": intent_name, "state": state}
        },
        "messages": [{"contentType": "PlainText", "content": text}]
    }

def _lex_elicit_slot(intent_name, slots, slot_to_elicit, message):

    if not isinstance(slots, dict):
        slots = {}


    if slot_to_elicit not in slots:
        return _lex_elicit_intent(message)


    clean_slots = {}
    for k, v in slots.items():
        if isinstance(v, dict) and v.get("value") and "interpretedValue" in v["value"]:
            clean_slots[k] = v
        else:
            clean_slots[k] = {"value": {"interpretedValue": None}}


    if slot_to_elicit not in clean_slots:
        clean_slots[slot_to_elicit] = {"value": {"interpretedValue": None}}

    return {
        "sessionState": {
            "dialogAction": {"type": "ElicitSlot", "slotToElicit": slot_to_elicit},
            "intent": {"name": intent_name, "slots": clean_slots, "state": "InProgress"}
        },
        "messages": [{"contentType": "PlainText", "content": message}]
    }

def _lex_elicit_intent(message):

    return {
        "sessionState": {
            "dialogAction": {"type": "ElicitIntent"}
        },
        "messages": [{"contentType": "PlainText", "content": message}]
    }

def _get_slot(slot_obj):
    if slot_obj and isinstance(slot_obj, dict):
        v = slot_obj.get('value') or {}
        return v.get('interpretedValue')
    return None

# -------- Domain helpers --------
def _get_balance_from_ddb(user_name):
    try:
        uname = user_name.strip().title()  # Normalize capitalization
        scan_resp = table.scan(
            FilterExpression=boto3.dynamodb.conditions.Attr('Name').eq(uname)
        )
        items = scan_resp.get('Items', [])
        if items:
            return float(items[0].get('AccountBalance', 0))
    except Exception as e:
        print("❌ DynamoDB balance lookup failed:", str(e))
    return None

def _find_nearby_atm(location_text=None):
    try:
        index = PLACE_INDEX
        lat, lng = None, None

        if location_text and location_text.strip():
            geo_resp = location_client.search_place_index_for_text(
                IndexName=index, Text=location_text.strip(), MaxResults=1
            )
            results = geo_resp.get("Results", [])
            if results:
                lng, lat = results[0]["Place"]["Geometry"]["Point"]  # [lng, lat]

        if lat is not None and lng is not None:
            search_resp = location_client.search_place_index_for_text(
                IndexName=index, Text="ATM", BiasPosition=[lng, lat], MaxResults=3
            )
        else:
            search_resp = location_client.search_place_index_for_text(
                IndexName=index, Text="ATM near Canton, MI", MaxResults=3
            )

        ats = search_resp.get("Results", [])
        if not ats:
            return f"I couldn’t find any ATMs near {location_text or 'your area'}."

        lines = [f"Here are the nearest ATMs around {location_text or 'your area'}:"]
        for i, r in enumerate(ats[:3]):
            place = r.get("Place", {})
            label = place.get("Label", "ATM")
            parts = [place.get(k) for k in ("Street", "Municipality", "Region") if place.get(k)]
            addr = ", ".join(parts) if parts else label
            lines.append(f"{i+1}. {label} — {addr}")
        return "\n".join(lines)

    except Exception as e:
        print("❌ Error fetching ATMs:", str(e))
        return "Sorry, I couldn’t fetch ATM locations right now."

# -------- Main handler --------
def lambda_handler(event, context):
    session_id = event.get("sessionId", str(uuid.uuid4()))

    intent_name = event['sessionState']['intent']['name']
    slots       = event['sessionState']['intent'].get('slots') or {}
    transcript  = (event.get('inputTranscript') or '').lower()

    # Extract slots if present
    card_type = _get_slot(slots.get('CardType'))
    location  = _get_slot(slots.get('Location'))
    user_name = _get_slot(slots.get('UserName'))


    # SQS async log (with session id as attribute)
    msg = {
        "requestId": str(uuid.uuid4()),
        "timestamp": datetime.utcnow().isoformat(),
        "sessionId": session_id,
        "intent": intent_name,
        "transcript": transcript,
        "slots": {"CardType": card_type, "Location": location, "UserName": user_name}
    }
    if SQS_URL:
        try:
            resp = sqs.send_message(
                QueueUrl=SQS_URL,
                MessageBody=json.dumps(msg),
                MessageAttributes={"SessionId": {"DataType": "String", "StringValue": session_id}}
            )
            print("✅ Sent to SQS:", resp.get("MessageId"))
        except Exception as e:
            print("❌ SQS send failed:", str(e))


    lower_intent = intent_name.lower()
    wants_balance = (lower_intent == "balanceintent") or ("balance" in transcript)

    if wants_balance:
        if not user_name:

            if "UserName" in (slots.keys() if isinstance(slots, dict) else []):
                return _lex_elicit_slot(intent_name, slots, "UserName",
                                        "Please tell me your name to check your balance.")
            else:
                return _lex_elicit_intent("Please tell me your name and say, for example: 'I am Alex Morgan. Check my balance.'")

        bal = _get_balance_from_ddb(user_name)
        if bal is not None:
            return _lex_close(intent_name, f"{user_name}, your current account balance is ${bal:.2f}.")
        else:
            return _lex_close(intent_name, f"Sorry, I couldn’t find an account for {user_name}.")

    # Card block
    if ("block" in transcript) or card_type:
        return _lex_close(intent_name, f"Okay — initiated block on your {card_type or 'specified'} card.")

    # Find ATM
    if (lower_intent == "findatmintent") or ("atm" in transcript):
        return _lex_close(intent_name, _find_nearby_atm(location))

    # Greetings / default
    if ("hello" in transcript) or ("hi" in transcript):
        return _lex_close(intent_name, "Hi! I’m FinBot — how can I help you today?")

    return _lex_close(intent_name, "I can help you with balances, card management, or finding ATMs.")
