# CloudTrail Athena table — schema, DDL, and key columns

## Contents
- [Recreating the table (partition-projection DDL)](#ddl)
- [Partition columns](#partitions)
- [Frequently used columns](#columns)
- [The useridentity struct](#useridentity)
- [userIdentity.type values (what each means)](#types)

<a name="ddl"></a>
## Recreating the table (partition-projection DDL)

Partition projection means partitions are computed from config — no crawler, no
`ADD PARTITION`. The `storage.location.template` hardcodes `/CloudTrail/`, which
**excludes `CloudTrail-Digest/` and `CloudTrail-Insight/`** objects (those are not
event logs and would otherwise cause "no records" read errors). `region` enum is
the 17 commercial regions; extend if you add govcloud/opt-in regions. `timestamp`
range starts at the trail's first delivery month.

```sql
CREATE EXTERNAL TABLE IF NOT EXISTS security_audit.orgtrail_events (
    eventversion STRING,
    useridentity STRUCT<
        type: STRING, principalid: STRING, arn: STRING, accountid: STRING,
        invokedby: STRING, accesskeyid: STRING, username: STRING,
        onbehalfof: STRUCT<userid: STRING, identitystorearn: STRING>,
        sessioncontext: STRUCT<
            attributes: STRUCT<mfaauthenticated: STRING, creationdate: STRING>,
            sessionissuer: STRUCT<type: STRING, principalid: STRING, arn: STRING,
                                  accountid: STRING, username: STRING>,
            ec2roledelivery: STRING,
            webidfederationdata: STRUCT<federatedprovider: STRING,
                                        attributes: map<string,string>>
        >
    >,
    eventtime STRING, eventsource STRING, eventname STRING, awsregion STRING,
    sourceipaddress STRING, useragent STRING, errorcode STRING, errormessage STRING,
    requestparameters STRING, responseelements STRING, additionaleventdata STRING,
    requestid STRING, eventid STRING, readonly STRING,
    resources ARRAY<STRUCT<arn: STRING, accountid: STRING, type: STRING>>,
    eventtype STRING, apiversion STRING, recipientaccountid STRING,
    serviceeventdetails STRING, sharedeventid STRING, vpcendpointid STRING,
    vpcendpointaccountid STRING, eventcategory STRING,
    addendum STRUCT<reason: STRING, updatedfields: STRING,
                    originalrequestid: STRING, originaleventid: STRING>,
    sessioncredentialfromconsole STRING, edgedevicedetails STRING,
    tlsdetails STRUCT<tlsversion: STRING, ciphersuite: STRING,
                      clientprovidedhostheader: STRING>
  )
PARTITIONED BY (account_id STRING, region STRING, `timestamp` STRING)
ROW FORMAT SERDE 'org.apache.hive.hcatalog.data.JsonSerDe'
STORED AS INPUTFORMAT 'com.amazon.emr.cloudtrail.CloudTrailInputFormat'
OUTPUTFORMAT 'org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat'
LOCATION 's3://aws-cloudtrail-orgtrail-auditing/AWSLogs/o-myg4gwms6g/'
TBLPROPERTIES (
  'projection.enabled'='true',
  'projection.account_id.type'='enum',
  'projection.account_id.values'='032910104816,104172960781,175653771263,257498453293,430067032494',
  'projection.region.type'='enum',
  'projection.region.values'='ap-northeast-1,ap-northeast-2,ap-northeast-3,ap-south-1,ap-southeast-1,ap-southeast-2,ca-central-1,eu-central-1,eu-north-1,eu-west-1,eu-west-2,eu-west-3,sa-east-1,us-east-1,us-east-2,us-west-1,us-west-2',
  'projection.timestamp.type'='date',
  'projection.timestamp.format'='yyyy/MM/dd',
  'projection.timestamp.interval'='1',
  'projection.timestamp.interval.unit'='DAYS',
  'projection.timestamp.range'='2025/06/01,NOW',
  'storage.location.template'='s3://aws-cloudtrail-orgtrail-auditing/AWSLogs/o-myg4gwms6g/${account_id}/CloudTrail/${region}/${timestamp}'
)
```

The `CloudTrailInputFormat` unwraps the `{"Records":[…]}` gzip files into rows.
`JsonSerDe` maps fields case-insensitively.

<a name="partitions"></a>
## Partition columns (the cost levers)

| Column | Meaning | Format |
|---|---|---|
| `account_id` | org member account that generated the event | 12-digit string |
| `region` | AWS region | e.g. `us-west-2` |
| `"timestamp"` | S3 **delivery** date (≈ event date, with lag) | `yyyy/MM/dd`, quoted (reserved word) |

Always bound **`"timestamp"`** (the cost lever). Deliberately leave `account_id`
and `region` **unfiltered** by default — all real activity is one account +
`us-west-2`, so an unexpected account/region is an anomaly worth surfacing, and the
extra scan is cheap (see SKILL.md, "bound the date, leave account/region open").
Note `"timestamp"` is delivery-based — see the freshness / midnight-boundary
caveats in SKILL.md. For exact event time use the `eventtime` column (ISO8601
string, e.g. `2026-06-29T22:51:47Z`).

<a name="columns"></a>
## Frequently used columns

| Column | Type | Notes |
|---|---|---|
| `eventtime` | STRING | ISO8601 UTC; the true event time |
| `eventsource` | STRING | e.g. `secretsmanager.amazonaws.com` |
| `eventname` | STRING | e.g. `GetSecretValue`, `AssumeRole`, `ConsoleLogin` |
| `sourceipaddress` | STRING | caller IP (or an AWS service name for service calls) |
| `useragent` | STRING | SDK/tool signature — useful for fingerprinting automation |
| `errorcode` | STRING | NULL/blank = success; e.g. `AccessDenied`, `*NotFoundException` |
| `errormessage` | STRING | human-readable failure detail |
| `requestparameters` | STRING (JSON) | request inputs — use `json_extract_scalar` or `LIKE` |
| `responseelements` | STRING (JSON) | response outputs — often has created-resource IDs |
| `additionaleventdata` | STRING (JSON) | extra context (e.g. MFA on `ConsoleLogin`) |
| `serviceeventdetails` | STRING (JSON) | for service-initiated events |
| `resources` | ARRAY<STRUCT<arn,accountid,type>> | affected resources — use `filter(...)` lambda |
| `readonly` | STRING | `"true"`/`"false"` |
| `eventtype` | STRING | `AwsApiCall`, `AwsServiceEvent`, `AwsConsoleSignIn`, … |
| `recipientaccountid` | STRING | account that received/owns the event |

<a name="useridentity"></a>
## The useridentity struct

| Path | Meaning |
|---|---|
| `useridentity.type` | principal kind — see table below |
| `useridentity.arn` | full ARN of caller (for AssumedRole includes the session name, often an email) |
| `useridentity.username` | user name (IAMUser/Root) |
| `useridentity.principalid` | unique principal id; `Anonymous` for anonymous |
| `useridentity.accountid` | caller's account; `anonymous` for unauthenticated |
| `useridentity.accesskeyid` | access key used (pivot on this to trace a key) |
| `useridentity.sessioncontext.sessionissuer.arn` | for AssumedRole: the underlying role ARN |
| `useridentity.sessioncontext.attributes.mfaauthenticated` | `"true"`/`"false"` |
| `useridentity.invokedby` | set when an AWS service made the call (e.g. `config.amazonaws.com`) |

<a name="types"></a>
## userIdentity.type values

| Value | Meaning |
|---|---|
| `Root` | account root user — investigate any usage |
| `IAMUser` | long-term IAM user (static keys) |
| `AssumedRole` | STS role session (SSO, EC2/ECS role, cross-account assume) |
| `FederatedUser` | `GetFederationToken` session |
| `AWSAccount` | another AWS account (cross-account) where the specific principal isn't resolvable — **also how anonymous requests appear** (with `accountid`/`principalid` = anonymous/Anonymous) |
| `AWSService` | an AWS service acting on your behalf |
| `IdentityCenterUser` | IAM Identity Center (SSO) user |
| `Unknown` | unresolved |
