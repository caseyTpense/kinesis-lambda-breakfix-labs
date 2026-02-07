# Kinesis to Lambda Break-Fix Labs

## Lab Scenarios

### Lab 1: Iterator Age Issue (Slow Processing)
**Problem**: Lambda not processing fast enough, iterator age increasing
**Root Cause**: Insufficient concurrency, batch size too large
**Fix**: Increase parallelization factor, reduce batch size

### Lab 2: Permission Denied (IAM Issue)
**Problem**: Lambda can't read from Kinesis stream
**Root Cause**: Missing IAM permissions
**Fix**: Add kinesis:GetRecords, kinesis:GetShardIterator, kinesis:DescribeStream

### Lab 3: Poison Pill (Bad Record)
**Problem**: Lambda failing repeatedly on same record
**Root Cause**: Malformed data causing exception, blocking shard
**Fix**: Add error handling, configure bisect on function error

### Lab 4: Throttling (Too Many Requests)
**Problem**: Lambda being throttled, records backing up
**Root Cause**: Account/function concurrency limits
**Fix**: Increase reserved concurrency, add retry configuration

### Lab 5: Timeout (Long Processing)
**Problem**: Lambda timing out before processing batch
**Root Cause**: Timeout too short for batch size
**Fix**: Increase timeout or reduce batch size

## Deployment Order
1. Deploy each lab
2. Test to confirm issue exists
3. Provide fix instructions
4. Validate fix works
