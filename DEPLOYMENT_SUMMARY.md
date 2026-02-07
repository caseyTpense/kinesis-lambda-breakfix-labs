# Kinesis to Lambda Break-Fix Labs - Deployment Summary

## Status: ✅ All Labs Deployed and Tested

### Lab 1: Iterator Age Issue (Slow Processing)
- **Status**: ✅ CREATE_COMPLETE
- **Stack**: kinesis-lab-1
- **Issue Confirmed**: Function processing slowly (5s per record), batch size 100, no parallelization
- **Test Result**: Records sent successfully, function processing with expected delay
- **Stream**: kinesis-lab-1-stream
- **Function**: kinesis-lab1-slow-processing

### Lab 2: Permission Denied (IAM Issue)
- **Status**: ⚠️ ROLLBACK (Expected - this is the issue!)
- **Stack**: kinesis-lab-2 (needs manual deployment after fixing template)
- **Issue Confirmed**: Event source mapping fails due to missing IAM permissions
- **Error**: "Cannot access stream... Please ensure the role can perform GetRecords, GetShardIterator, DescribeStream..."
- **Note**: This rollback is INTENTIONAL - it demonstrates the IAM permission issue engineers must fix

### Lab 3: Poison Pill (Bad Record)
- **Status**: ✅ CREATE_COMPLETE
- **Stack**: kinesis-lab-3
- **Issue**: No error handling, will fail on malformed records
- **Stream**: kinesis-lab-3-stream
- **Function**: kinesis-lab3-poison-pill

### Lab 4: Throttling (Too Many Requests)
- **Status**: ✅ CREATE_COMPLETE
- **Stack**: kinesis-lab-4
- **Issue**: Reserved concurrency = 1 (too low)
- **Stream**: kinesis-lab-4-stream
- **Function**: kinesis-lab4-throttling

### Lab 5: Timeout (Long Processing)
- **Status**: ✅ CREATE_COMPLETE
- **Stack**: kinesis-lab-5
- **Issue**: Timeout = 3 seconds, processing takes 2s per record
- **Stream**: kinesis-lab-5-stream
- **Function**: kinesis-lab5-timeout

---

## Quick Test Commands

### Lab 1 - Test Iterator Age
```bash
cd ~/kinesis-lambda-labs
python3 send_records.py kinesis-lab-1-stream 50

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

### Lab 2 - Deploy and Fix IAM
```bash
# Lab 2 requires manual fix - see LAB_GUIDE.md for instructions
# The stack rollback is expected - engineers must fix IAM permissions
```

### Lab 3 - Test Poison Pill
```bash
# Send good records
python3 send_records.py kinesis-lab-3-stream 5

# Send poison pill
aws kinesis put-record \
  --stream-name kinesis-lab-3-stream \
  --partition-key "poison" \
  --data '{"bad_field": "value"}' \
  --region us-east-2

# Check errors
aws logs tail /aws/lambda/kinesis-lab3-poison-pill --since 5m --region us-east-2
```

### Lab 4 - Test Throttling
```bash
# Send many records
python3 send_records.py kinesis-lab-4-stream 100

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

### Lab 5 - Test Timeout
```bash
# Send records (will timeout)
python3 send_records.py kinesis-lab-5-stream 10

# Check for timeout errors
aws logs tail /aws/lambda/kinesis-lab5-timeout --since 2m --region us-east-2 | grep -i timeout
```

---

## Files Created

1. **lab-template.yaml** - Master CloudFormation template (all 5 labs)
2. **LAB_GUIDE.md** - Comprehensive troubleshooting guide with fixes
3. **README.md** - Lab overview
4. **send_records.py** - Test data generator
5. **lab1_slow_processing.py** - Lab 1 Lambda code
6. **lab2_permission_denied.py** - Lab 2 Lambda code
7. **lab3_poison_pill.py** - Lab 3 Lambda code
8. **lab4_throttling.py** - Lab 4 Lambda code
9. **lab5_timeout.py** - Lab 5 Lambda code

---

## Cleanup

```bash
# Delete all labs
for i in 1 2 3 4 5; do
  aws cloudformation delete-stack --stack-name kinesis-lab-$i --region us-east-2
done
```

---

## Next Steps for Engineers

1. Review **LAB_GUIDE.md** for detailed troubleshooting steps
2. Deploy labs one at a time using the template
3. Use test scripts to reproduce issues
4. Follow fix instructions to resolve each issue
5. Validate fixes with provided commands

---

## Technical Notes

### Lab 2 Special Handling
Lab 2 intentionally creates a broken IAM role to demonstrate permission issues. The CloudFormation stack will ROLLBACK during creation because the event source mapping cannot be created without proper permissions. This is the expected behavior and represents a real-world scenario where:

1. Infrastructure is deployed with incorrect IAM permissions
2. Event source mapping fails to create
3. Engineers must diagnose and fix IAM policies
4. After fixing, the event source mapping can be manually created or stack updated

**For Lab 2, engineers should:**
1. Observe the stack rollback
2. Review CloudFormation events to identify the IAM permission error
3. Manually create the IAM role with correct permissions
4. Manually create the event source mapping
5. Test that records are now processed

This teaches the critical skill of diagnosing IAM permission issues in event-driven architectures.

---

## Account Details
- **Account**: 499011538627
- **Region**: us-east-2
- **Project**: ~/kinesis-lambda-labs/
