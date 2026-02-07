import json

def lambda_handler(event, context):
    """
    Lab 4: Throttling - will hit concurrency limits.
    Deployed with very low reserved concurrency.
    """
    print(f"Processing {len(event['Records'])} records")
    
    for record in event['Records']:
        payload = json.loads(record['kinesis']['data'])
        print(f"Record: {payload}")
    
    return {'statusCode': 200}
