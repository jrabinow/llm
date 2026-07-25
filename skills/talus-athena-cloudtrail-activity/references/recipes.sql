-- =====================================================================
-- CloudTrail activity-query recipes (Athena / security_audit.orgtrail_events)
-- Bound the date range ("timestamp", yyyy/MM/dd) on every query — that is the
-- cost lever. Deliberately DO NOT filter account_id/region by default: all real
-- activity is one account + us-west-2, so an unexpected account/region is itself
-- an anomaly. Keep account_id + region in the output so surprises surface.
-- Replace <placeholders>. Add an account_id/region predicate only to scope INTO
-- an already-identified finding.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. All activity referencing a resource (secret / bucket / role / key)
--    Broad first pass. Match precisely later (recipe 1b) to avoid siblings.
-- ---------------------------------------------------------------------
SELECT "timestamp", eventtime, account_id, region, eventsource, eventname,
       useridentity.arn AS actor, sourceipaddress, errorcode
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND (
        requestparameters   LIKE '%<identifier>%'
     OR responseelements    LIKE '%<identifier>%'
     OR additionaleventdata LIKE '%<identifier>%'
     OR serviceeventdetails LIKE '%<identifier>%'
     OR cardinality(filter(resources, r -> r.arn LIKE '%<identifier>%')) > 0
  )
ORDER BY eventtime;

-- ---------------------------------------------------------------------
-- 1b. Precise resource match (avoids prod/ vs staging/ sibling confusion).
--     Accept BOTH the friendly name and the full ARN forms.
-- ---------------------------------------------------------------------
SELECT eventtime, account_id, region, eventname, useridentity.arn AS actor,
       sourceipaddress, errorcode
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND json_extract_scalar(requestparameters, '$.secretId') IN (
        '<prod/exact/name>',
        'arn:aws:secretsmanager:us-west-2:<acct>:secret:<prod/exact/name>-<suffix>'
  )
ORDER BY eventtime;

-- ---------------------------------------------------------------------
-- 2. Who is behind an IP address? (attribution)
--    account_id/region in the GROUP BY so cross-account/region use of the IP shows.
-- ---------------------------------------------------------------------
SELECT useridentity.type AS id_type, useridentity.arn AS arn,
       useridentity.username AS username, useridentity.accountid AS caller_account,
       count(*) AS events, count(distinct account_id) AS accounts,
       count(distinct region) AS regions,
       min(eventtime) AS first_seen, max(eventtime) AS last_seen,
       count(distinct eventname) AS distinct_actions
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND sourceipaddress = '<ip>'
GROUP BY 1,2,3,4
ORDER BY events DESC;

-- ---------------------------------------------------------------------
-- 3. What did a principal do? (activity profile: reads vs writes vs denials)
--    Blank errorcode = succeeded. Get*/List*/Describe* = read.
-- ---------------------------------------------------------------------
SELECT eventsource, eventname, coalesce(errorcode,'') AS errorcode, count(*) AS n,
       count(distinct account_id) AS accounts, count(distinct region) AS regions,
       min(eventtime) AS first_seen, max(eventtime) AS last_seen
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND useridentity.arn = '<arn>'
GROUP BY eventsource, eventname, coalesce(errorcode,'')
ORDER BY n DESC;

-- ---------------------------------------------------------------------
-- 3b. Successful mutations only by a principal (the impactful actions)
-- ---------------------------------------------------------------------
SELECT eventtime, account_id, region, eventsource, eventname, requestparameters
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND useridentity.arn = '<arn>'
  AND (errorcode IS NULL OR errorcode = '')
  AND eventname NOT LIKE 'Get%' AND eventname NOT LIKE 'List%'
  AND eventname NOT LIKE 'Describe%'
ORDER BY eventtime;

-- ---------------------------------------------------------------------
-- 4. Anonymous / cross-account principal sweep (naturally all-account/region).
--    The critical question: did any anonymous request SUCCEED (blank errorcode)?
--    principalid uses BOTH 'Anonymous' AND 'ANONYMOUS_PRINCIPAL' in real data
--    (e.g. EFS NewClientConnection) — match both or you silently miss rows.
--    invokedby='AWS Internal' marks benign AWS-internal service telemetry, not an
--    external unauthenticated caller — surface it (below) to disambiguate.
-- ---------------------------------------------------------------------
SELECT useridentity.type AS id_type, coalesce(useridentity.accountid,'') AS caller_account,
       coalesce(useridentity.principalid,'') AS principalid,
       coalesce(useridentity.invokedby,'') AS invokedby, eventsource, eventname,
       coalesce(errorcode,'ALLOWED') AS result, count(*) AS n,
       count(distinct account_id) AS target_accounts,
       min(eventtime) AS first_seen, max(eventtime) AS last_seen
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND (
        useridentity.type = 'AWSAccount'
     OR lower(coalesce(useridentity.accountid,'')) = 'anonymous'
     OR useridentity.principalid IN ('Anonymous','ANONYMOUS_PRINCIPAL')
  )
GROUP BY 1,2,3,4,5,6,7
ORDER BY n DESC;

-- ---------------------------------------------------------------------
-- 5. Root account usage (any is worth reviewing; all-account by design)
-- ---------------------------------------------------------------------
SELECT eventtime, account_id, region, eventname, sourceipaddress, errorcode
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND useridentity.type = 'Root'
ORDER BY eventtime;

-- ---------------------------------------------------------------------
-- 6. Console logins (incl. failures + MFA). Global sign-in events are recorded
--    in us-east-1 — but don't pre-filter region; surface it in output instead.
-- ---------------------------------------------------------------------
SELECT eventtime, account_id, region, useridentity.arn AS actor, sourceipaddress,
       json_extract_scalar(responseelements, '$.ConsoleLogin') AS result,
       json_extract_scalar(additionaleventdata, '$.MFAUsed') AS mfa
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND eventname = 'ConsoleLogin'
ORDER BY eventtime;

-- ---------------------------------------------------------------------
-- 7. Trace a specific access key across all activity
-- ---------------------------------------------------------------------
SELECT eventtime, account_id, region, eventsource, eventname,
       useridentity.arn AS actor, sourceipaddress, errorcode
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND useridentity.accesskeyid = '<AKIA... or ASIA...>'
ORDER BY eventtime;

-- ---------------------------------------------------------------------
-- 8. Denied-call summary for a window (which principals hit AccessDenied, on what).
--    Note: denied calls often omit requestparameters (target not recorded).
--    account_id/region in output shows where the denials occurred.
-- ---------------------------------------------------------------------
SELECT useridentity.arn AS actor, account_id, region, eventsource, eventname,
       errorcode, count(*) AS n
FROM security_audit.orgtrail_events
WHERE "timestamp" BETWEEN '<yyyy/MM/dd>' AND '<yyyy/MM/dd>'
  AND errorcode IN ('AccessDenied','UnauthorizedOperation','Client.UnauthorizedOperation')
GROUP BY 1,2,3,4,5,6
ORDER BY n DESC;
