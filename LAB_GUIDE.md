# Kinesis to Lambda Break-Fix Labs
## Hands-On Troubleshooting Scenarios

### Overview
Five realistic break-fix scenarios for Kinesis to Lambda workflows. Each lab presents a common production issue that engineers must diagnose and fix.

---

## Lab 1: Iterator Age Issue (Slow Processing)

### Scenario
Your Kinesis stream is backing up. The Lambda function is processing records, but the iterator age keeps increasing, indicating records are not being processed fast enough.

### Deploy
```bash
aws cloudformation create-stack \
  --stack-name kinesis-lab-1 \
  --template-body file://lab-template.yaml \
  --parameters ParameterKey=LabNumber,ParameterValue=1 \
  --capabilities CAPABILITY_IAM \
  --region us-east-2
```

### Test the Issue
```bash
# Send test records
STREAM_NAME=$(aws cloudformation describe-stacks --stack-name kinesis-lab-1 --region us-east-2 --query 'Stacks[0].Outputs[?OutputKey==`StreamName`].OutputValue' --output text)

for i in {1..50}; do
  aws kinesis put-record \
    --stream-name $STREAM_NAME \
    --partition-key "key-$i" \
    --data "{\"id\": $i, \"message\": \"test\"}" \
    --region us-east-2
done

# Check iterator age (should be increasing)
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name IteratorAge \
  --dimensions Name=FunctionName,Value=kinesis-lab1-slow-processing \
  --start-time $(date -u -v-10M +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 60 \
  --statistics Maximum \
  --region us-east-2
```

### Symptoms
- ✅ Lambda function is running
- ✅ No errors in logs
- ❌ Iterator age increasing
- ❌ Records backing up in stream

### Root Cause
1. **Batch size too large** (100 records)
2. **No parallelization** (ParallelizationFactor = 1)
3. **Slow processing** (5 seconds per record)

### Fix
```bash
# Update event source mapping
MAPPING_UUID=$(aws lambda list-event-source-mappings \
  --function-name kinesis-lab1-slow-processing \
  --region us-east-2 \
  --query 'EventSourceMappings[0].UUID' \
  --output text)

aws lambda update-event-source-mapping \
  --uuid $MAPPING_UUID \
  --batch-size 10 \
  --parallelization-factor 10 \
  --region us-east-2
```

### Validation
```bash
# Iterator age should decrease
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name IteratorAge \
  --dimensions Name=FunctionName,Value=kinesis-lab1-slow-processing \
  --start-time $(date -u -v-10M +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 60 \
  --statistics Maximum \
  --region us-east-2
```

### Learning Points
- Iterator age indicates processing lag
- Parallelization factor creates multiple concurrent invocations per shard
- Smaller batch sizes + higher parallelization = faster processing
- Trade-off: More invocations = higher cost

---

## Lab 2: Permission Denied (IAM Issue)

### Scenario
Lambda function is deployed but not processing any records. Event source mapping shows errors.

### Deploy
```bash
aws cloudformation create-stack \
  --stack-name kinesis-lab-2 \
  --template-body file://lab-template.yaml \
  --parameters ParameterKey=LabNumber,ParameterValue=2 \
  --capabilities CAPABILITY_IAM \
  --region us-east-2
```

### Test the Issue
```bash
# Send test records
STREAM_NAME=$(aws cloudformation describe-stacks --stack-name kinesis-lab-2 --region us-east-2 --query 'Stacks[0].Outputs[?OutputKey==`StreamName`].OutputValue' --output text)

aws kinesis put-record \
  --stream-name $STREAM_NAME \
  --partition-key "key-1" \
  --data '{"id": 1, "message": "test"}' \
  --region us-east-2

# Check event source mapping state
aws lambda get-event-source-mapping \
  --uuid $(aws lambda list-event-source-mappings --function-name kinesis-lab2-permission-denied --region us-east-2 --query 'EventSourceMappings[0].UUID' --output text) \
  --region us-east-2
```

### Symptoms
- ❌ Lambda not invoked
- ❌ Event source mapping shows "Problem" state
- ❌ Error: "Cannot access stream"

### Root Cause
IAM role missing Kinesis permissions:
- `kinesis:GetRecords`
- `kinesis:GetShardIterator`
- `kinesis:DescribeStream`
- `kinesis:ListShards`

### Fix
```bash
# Get role name
ROLE_NAME=$(aws lambda get-function --function-name kinesis-lab2-permission-denied --region us-east-2 --query 'Configuration.Role' --output text | awk -F'/' '{print $NF}')

# Add Kinesis permissions
aws iam put-role-policy \
  --role-name $ROLE_NAME \
  --policy-name KinesisReadPolicy \
  --policy-document '{
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Action": [
        "kinesis:GetRecords",
        "kinesis:GetShardIterator",
        "kinesis:DescribeStream",
        "kinesis:ListShards",
        "kinesis:ListStreams"
      ],
      "Resource": "*"
    }]
  }' \
  --region us-east-2
```

### Validation
```bash
# Event source mapping should become "Enabled"
aws lambda get-event-source-mapping \
  --uuid $(aws lambda list-event-source-mappings --function-name kinesis-lab2-permission-denied --region us-east-2 --query 'EventSourceMappings[0].UUID' --output text) \
  --region us-east-2 \
  --query 'State'

# Send test record and check logs
aws kinesis put-record \
  --stream-name $STREAM_NAME \
  --partition-key "key-test" \
  --data '{"id": 999, "message": "validation"}' \
  --region us-east-2

sleep 5

aws logs tail /aws/lambda/kinesis-lab2-permission-denied --since 2m --region us-east-2
```

### Learning Points
- Event source mapping requires specific IAM permissions
- Check event source mapping state for errors
- Use least privilege: scope permissions to specific stream ARN

---

## Lab 3: Poison Pill (Bad Record)

### Scenario
Lambda processing one shard stops completely. Other shards continue processing. Function shows repeated errors on same record.

### Deploy
```bash
aws cloudformation create-stack \
  --stack-name kinesis-lab-3 \
  --template-body file://lab-template.yaml \
  --parameters ParameterKey=LabNumber,ParameterValue=3 \
  --capabilities CAPABILITY_IAM \
  --region us-east-2
```

### Test the Issue
```bash
STREAM_NAME=$(aws cloudformation describe-stacks --stack-name kinesis-lab-3 --region us-east-2 --query 'Stacks[0].Outputs[?OutputKey==`StreamName`].OutputValue' --output text)

# Send good records
for i in {1..5}; do
  aws kinesis put-record \
    --stream-name $STREAM_NAME \
    --partition-key "key-$i" \
    --data "{\"required_field\": \"value$i\", \"divisor\": 10}" \
    --region us-east-2
done

# Send poison pill (missing required_field)
aws kinesis put-record \
  --stream-name $STREAM_NAME \
  --partition-key "key-poison" \
  --data '{"bad_field": "value", "divisor": 10}' \
  --region us-east-2

# Send more good records (these will be blocked)
for i in {6..10}; do
  aws kinesis put-record \
    --stream-name $STREAM_NAME \
    --partition-key "key-$i" \
    --data "{\"required_field\": \"value$i\", \"divisor\": 10}" \
    --region us-east-2
done

# Check errors
aws logs tail /aws/lambda/kinesis-lab3-poison-pill --since 5m --region us-east-2 | grep ERROR
```

### Symptoms
- ❌ Lambda repeatedly failing on same record
- ❌ Shard processing blocked
- ❌ Records after poison pill not processed
- ✅ Error: KeyError: 'required_field'

### Root Cause
1. No error handling in Lambda
2. BisectBatchOnFunctionError not enabled
3. Bad record blocks entire shard

### Fix Option 1: Add Error Handling (Recommended)
```python
# Update Lambda function code
import json

def lambda_handler(event, context):
    print(f"Processing {len(event['Records'])} records")
    
    for record in event['Records']:
        try:
            payload = json.loads(record['kinesis']['data'])
            value = payload.get('required_field', 'default')
            divisor = payload.get('divisor', 1)
            
            if divisor == 0:
                raise ValueError("Divisor cannot be zero")
            
            result = 100 / divisor
            print(f"Processed: {value}, Result: {result}")
            
        except Exception as e:
            # Log error and continue processing
            print(f"ERROR processing record: {e}")
            print(f"Bad record: {record}")
            # Optionally send to DLQ
            continue
    
    return {'statusCode': 200}
```

### Fix Option 2: Enable Bisect on Function Error
```bash
MAPPING_UUID=$(aws lambda list-event-source-mappings \
  --function-name kinesis-lab3-poison-pill \
  --region us-east-2 \
  --query 'EventSourceMappings[0].UUID' \
  --output text)

aws lambda update-event-source-mapping \
  --uuid $MAPPING_UUID \
  --bisect-batch-on-function-error \
  --maximum-retry-attempts 2 \
  --region us-east-2
```

### Validation
```bash
# Send another poison pill
aws kinesis put-record \
  --stream-name $STREAM_NAME \
  --partition-key "key-test-poison" \
  --data '{"bad": "data"}' \
  --region us-east-2

# Send good record after
aws kinesis put-record \
  --stream-name $STREAM_NAME \
  --partition-key "key-after-poison" \
  --data '{"required_field": "after", "divisor": 5}' \
  --region us-east-2

# Good record should be processed
aws logs tail /aws/lambda/kinesis-lab3-poison-pill --since 2m --region us-east-2
```

### Learning Points
- Always add error handling in Lambda
- BisectBatchOnFunctionError splits batch to isolate bad records
- Configure maximum retry attempts
- Consider DLQ for failed records
- One bad record can block entire shard without proper handling

---

## Lab 4: Throttling (Too Many Requests)

### Scenario
High volume of records in Kinesis, but Lambda is throttled. Records backing up despite function working correctly.

### Deploy
```bash
aws cloudformation create-stack \
  --stack-name kinesis-lab-4 \
  --template-body file://lab-template.yaml \
  --parameters ParameterKey=LabNumber,ParameterValue=4 \
  --capabilities CAPABILITY_IAM \
  --region us-east-2
```

### Test the Issue
```bash
STREAM_NAME=$(aws cloudformation describe-stacks --stack-name kinesis-lab-4 --region us-east-2 --query 'Stacks[0].Outputs[?OutputKey==`StreamName`].OutputValue' --output text)

# Send many records quickly
for i in {1..100}; do
  aws kinesis put-record \
    --stream-name $STREAM_NAME \
    --partition-key "key-$i" \
    --data "{\"id\": $i}" \
    --region us-east-2 &
done
wait

# Check throttles
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Throttles \
  --dimensions Name=FunctionName,Value=kinesis-lab4-throttling \
  --start-time $(date -u -v-10M +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 60 \
  --statistics Sum \
  --region us-east-2
```

### Symptoms
- ❌ Lambda throttled
- ❌ Records backing up
- ✅ Function works when invoked
- ❌ ConcurrentExecutions hitting limit

### Root Cause
Reserved concurrency set to 1 (too low for workload)

### Fix
```bash
# Increase reserved concurrency
aws lambda put-function-concurrency \
  --function-name kinesis-lab4-throttling \
  --reserved-concurrent-executions 10 \
  --region us-east-2

# Or remove reservation to use account limit
aws lambda delete-function-concurrency \
  --function-name kinesis-lab4-throttling \
  --region us-east-2
```

### Validation
```bash
# Send more records
for i in {101..200}; do
  aws kinesis put-record \
    --stream-name $STREAM_NAME \
    --partition-key "key-$i" \
    --data "{\"id\": $i}" \
    --region us-east-2 &
done
wait

# Throttles should be zero or much lower
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Throttles \
  --dimensions Name=FunctionName,Value=kinesis-lab4-throttling \
  --start-time $(date -u -v-5M +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 60 \
  --statistics Sum \
  --region us-east-2
```

### Learning Points
- Reserved concurrency limits function scaling
- Check account-level concurrency limits
- Monitor Throttles metric
- Balance cost vs performance with concurrency settings

---

## Lab 5: Timeout (Long Processing)

### Scenario
Lambda function timing out before completing batch processing. Some records processed, others lost.

### Deploy
```bash
aws cloudformation create-stack \
  --stack-name kinesis-lab-5 \
  --template-body file://lab-template.yaml \
  --parameters ParameterKey=LabNumber,ParameterValue=5 \
  --capabilities CAPABILITY_IAM \
  --region us-east-2
```

### Test the Issue
```bash
STREAM_NAME=$(aws cloudformation describe-stacks --stack-name kinesis-lab-5 --region us-east-2 --query 'Stacks[0].Outputs[?OutputKey==`StreamName`].OutputValue' --output text)

# Send records (batch of 10 will take 20 seconds, timeout is 3 seconds)
for i in {1..10}; do
  aws kinesis put-record \
    --stream-name $STREAM_NAME \
    --partition-key "key-$i" \
    --data "{\"id\": $i}" \
    --region us-east-2
done

# Check for timeout errors
sleep 10
aws logs tail /aws/lambda/kinesis-lab5-timeout --since 2m --region us-east-2 | grep -i timeout
```

### Symptoms
- ❌ Lambda timing out
- ❌ Error: "Task timed out after 3.00 seconds"
- ❌ Partial batch processing
- ❌ Records retried repeatedly

### Root Cause
Function timeout (3 seconds) too short for batch processing time (20+ seconds)

### Fix Option 1: Increase Timeout
```bash
aws lambda update-function-configuration \
  --function-name kinesis-lab5-timeout \
  --timeout 60 \
  --region us-east-2
```

### Fix Option 2: Reduce Batch Size
```bash
MAPPING_UUID=$(aws lambda list-event-source-mappings \
  --function-name kinesis-lab5-timeout \
  --region us-east-2 \
  --query 'EventSourceMappings[0].UUID' \
  --output text)

aws lambda update-event-source-mapping \
  --uuid $MAPPING_UUID \
  --batch-size 1 \
  --region us-east-2
```

### Validation
```bash
# Send more records
for i in {11..20}; do
  aws kinesis put-record \
    --stream-name $STREAM_NAME \
    --partition-key "key-$i" \
    --data "{\"id\": $i}" \
    --region us-east-2
done

# Should complete successfully
sleep 10
aws logs tail /aws/lambda/kinesis-lab5-timeout --since 2m --region us-east-2
```

### Learning Points
- Timeout must accommodate batch processing time
- Consider: batch_size × processing_time_per_record
- Add buffer for cold starts and network latency
- Smaller batches = more invocations = higher cost
- Balance timeout vs batch size for cost/performance

---

## Cleanup

```bash
# Delete all labs
for i in {1..5}; do
  aws cloudformation delete-stack --stack-name kinesis-lab-$i --region us-east-2
done
```

---

## Summary Table

| Lab | Issue | Root Cause | Fix | Key Metric |
|-----|-------|------------|-----|------------|
| 1 | Slow Processing | Large batch, no parallelization | Reduce batch size, increase parallelization | Iterator Age |
| 2 | Permission Denied | Missing IAM permissions | Add Kinesis read permissions | Event Source State |
| 3 | Poison Pill | No error handling | Add try/catch, enable bisect | Error Rate |
| 4 | Throttling | Low concurrency limit | Increase reserved concurrency | Throttles |
| 5 | Timeout | Timeout too short | Increase timeout or reduce batch | Duration |

---

## Additional Resources

- [AWS Lambda Event Source Mapping](https://docs.aws.amazon.com/lambda/latest/dg/invocation-eventsourcemapping.html)
- [Kinesis Troubleshooting](https://docs.aws.amazon.com/streams/latest/dev/troubleshooting-consumers.html)
- [Lambda Best Practices](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html)
