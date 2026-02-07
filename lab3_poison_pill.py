import json

def lambda_handler(event, context):
    """
    Lab 3: Poison pill - fails on specific malformed data.
    No error handling, will block shard processing.
    """
    print(f"Processing {len(event['Records'])} records")
    
    for record in event['Records']:
        payload = json.loads(record['kinesis']['data'])
        
        # This will fail if 'required_field' is missing
        value = payload['required_field']  # KeyError if missing
        result = 100 / payload['divisor']  # ZeroDivisionError if 0
        
        print(f"Processed: {value}, Result: {result}")
    
    return {'statusCode': 200}
