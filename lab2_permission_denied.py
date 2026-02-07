import json

def lambda_handler(event, context):
    """
    Lab 2: Missing IAM permissions.
    This will fail when deployed without proper permissions.
    """
    print(f"Attempting to process {len(event['Records'])} records")
    
    for record in event['Records']:
        payload = json.loads(record['kinesis']['data'])
        print(f"Record: {payload}")
    
    return {'statusCode': 200}
