#!/usr/bin/env python3
"""Send test records to Kinesis stream."""
import boto3
import json
import sys
import base64

kinesis = boto3.client('kinesis', region_name='us-east-2')

def send_records(stream_name, count=20):
    """Send test records to stream."""
    print(f"Sending {count} records to {stream_name}...")
    
    for i in range(1, count + 1):
        data = json.dumps({'id': i, 'message': f'test-{i}'})
        
        response = kinesis.put_record(
            StreamName=stream_name,
            Data=data,
            PartitionKey=f'key-{i}'
        )
        
        if i % 10 == 0:
            print(f"  Sent {i}/{count} records")
    
    print(f"✅ Sent {count} records")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python3 send_records.py <stream-name> [count]")
        sys.exit(1)
    
    stream_name = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    
    send_records(stream_name, count)
