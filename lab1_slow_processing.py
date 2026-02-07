import json
import time

def lambda_handler(event, context):
    """
    Lab 1: Slow processing causing iterator age to increase.
    Intentionally slow to demonstrate the issue.
    """
    print(f"Processing {len(event['Records'])} records")
    
    for record in event['Records']:
        # Decode Kinesis data
        payload = json.loads(record['kinesis']['data'])
        print(f"Processing: {payload}")
        
        # Simulate slow processing (5 seconds per record)
        time.sleep(5)
    
    return {
        'statusCode': 200,
        'body': json.dumps(f'Processed {len(event["Records"])} records')
    }
