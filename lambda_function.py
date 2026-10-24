
import json
import urllib.parse

def lambda_handler(event, context):
    for record in event.get("Records", []):
        # Read the message received from SQS
        message_body = json.loads(record["body"])

        # SQS message body contains the S3 event
        for s3_record in message_body.get("Records", []):
            bucket = s3_record["s3"]["bucket"]["name"]
            key = urllib.parse.unquote_plus(
                s3_record["s3"]["object"]["key"]
            )

            print(f"Resume uploaded to bucket: {bucket}")
            print(f"Resume file key: {key}")

    return {
        "statusCode": 200,
        "body": json.dumps("S3 resume event processed")
    }
