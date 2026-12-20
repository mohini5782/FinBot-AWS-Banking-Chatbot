# FinBot | Serverless banking chatbot on AWS

**Mohini Patil · University of Michigan–Dearborn · ECE 528 Cloud Computing · Fall 2025**

FinBot lets users ask for a demo account balance, find ATMs near a city, or simulate a card block. I built the chat interface with HTML and JavaScript and used Python Lambda functions to connect Amazon Lex V2 to DynamoDB, Amazon Location Service, and an asynchronous notification workflow.

**Completed course project.** This repository preserves the source and an original screenshot. The archived interface has no active API endpoint configured. The original AWS resources and Lex bot export are outside this repository.

## Original demo

![FinBot returns three ATM results in Ann Arbor and acknowledges a simulated debit card block](docs/chat-preview.png)

The screenshot shows the 2025 deployment. The addresses are historical search results.

## How a request moves through AWS

```mermaid
flowchart TD
    UI["S3 web interface"] <-->|JSON| API["API Gateway"]
    API <--> LF0["LF0 · Chat handler"]
    LF0 <--> Lex["Amazon Lex V2"]
    Lex <--> LF1["LF1 · Fulfillment"]
    LF1 <-->|Balance| Db[(DynamoDB)]
    LF1 <-->|ATM search| Geo["Amazon Location Service"]
    LF1 -->|Request details| Queue["Amazon SQS"]
    Queue --> Worker["LF2 · Worker"]
    Worker --> SNS["Amazon SNS"]
    SNS --> Mail["Email subscription"]
```

For “find nearest atm near ann arbor”, Lex supplies the location to LF1. The function looks up the city's coordinates and uses them to guide a second search for up to three ATMs. If it cannot resolve the city, it falls back to Canton, Michigan.

LF1 also attempts to queue the request before it selects a reply. A separate worker publishes request details to SNS when a topic is configured. The chat can return without waiting for email delivery. A notification records a request and does not establish that a banking action succeeded.

## Source guide

| Component | Responsibility |
| --- | --- |
| [Web interface](frontend/Finbot.html) | Sends a message by HTTP POST and displays the response as text. |
| [LF0 · Chat handler](backend/LF0-chat_handler.py) | Calls Lex V2 RecognizeText and returns the first reply. |
| [LF1 · Fulfillment](backend/LF1-fulfillment.py) | Reads UserName, CardType and Location slots, handles requests and sends events to SQS. |
| [LF2 · Worker](backend/LF2-worker.py) | Reads SQS records and publishes their contents to SNS. |
| [GetUsers utility](backend/get_users.py) | Returns a page of DynamoDB records. The chat interface does not call this separate function. |

## Example requests

| Message | Behavior |
| --- | --- |
| I am Alex Morgan. Check my balance. | Scans for a matching Name and formats AccountBalance to two decimal places if found. |
| Find an ATM near Dearborn. | Searches the configured place index for ATM names and addresses. |
| Block my debit card. | Returns a simulated acknowledgment. No account record changes. |

## Reviewing the archive

Open the HTML file locally to inspect the interface. Sending a message displays an archive notice. The backend uses Python and Boto3. Each module exposes a lambda_handler entry point.

The original API accepted `{"message":"Hello"}` and returned a JSON object with a `response` string. LF0 reads `BOT_ID`, `ALIAS_ID` and `LOCALE_ID` (default en_US). The other functions use `DDB_TABLE` (ChatbotData), `PLACE_INDEX` (finbot-index), `SQS_URL` (fallback queue ChatbotQueue) and `SNS_TOPIC_ARN`. These settings describe the integration points for an independently configured AWS environment.

## Prototype boundaries

- LF0 starts a new Lex session per request, so follow-up messages may lose context. Include the name or city in the initial message.
- The balance lookup uses a name filter without authentication. GetUsers returns full records, and queued events include transcripts and slot values. Use fictional data only and keep the utility private.
- The public copy removes the original API URL, moves Lex identifiers into configuration, and omits full-event debug logging. The screenshot preserves the original interface.
