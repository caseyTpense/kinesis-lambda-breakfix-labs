import json
import time

def lambda_handler(event, context):
    """
    Lab 5: Timeout - processing takes longer than timeout.
    Deployed with 3-second timeout but needs 10+ seconds.
    """
    print(f"Processing {len(event['Records'])} records")
    
    for record in event['Records']:
        payload = json.loads(record['kinesis']['data'])
        print(f"Processing: {payload}")
        
        # Simulate long processing
        time.sleep(2)
    
    return {'statusCode': 200}
