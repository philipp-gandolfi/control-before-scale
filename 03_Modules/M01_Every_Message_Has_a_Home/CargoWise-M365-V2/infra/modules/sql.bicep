// Azure SQL, the store of V2's state (ADR-001, Engineering Standard 2): Entra ID only, TLS 1.2, serverless without
// auto-pause by default. Bicep creates the server and an empty database, nothing inside it. The schema
// (docs/sql/azure-sql.v1.sql) and the database users (azure-sql.v1.runtime-user.sql, azure-sql.v1.role-member.sql) are
// applied by a person in the Entra admin group under a change record (runbook, "The SQL store"); no workflow runs DDL
// (EM20-25). Backups: point-in-time restore for `backupRetentionDays`, on zone-redundant backup storage, and weekly
// long-term backups only as `longTermWeeklyRetention` says, none by default (EM20-30; the restore is in the runbook).
// The database's own metrics alert on-call: data space, failed connections of either kind, deadlocks (EM20-20).
// The firewall rules are a parameter; who may change them is on the runbook's first page.
param serverName string
param databaseName string
param location string
param tags object
@description('Entra group that administers the server')
param adminGroupName string
@description('Object ID of that group')
param adminGroupObjectId string
param tenantId string
@description('Serverless GP_S_Gen5_1 by default; the smallest provisioned tier is the alternative of decision B1')
param skuName string = 'GP_S_Gen5_1'
@description('-1: never pause, so the first call of a quiet morning does not wait for a resume')
param autoPauseDelay int = -1
@description('Firewall rules: name, start and end address')
param firewallRules array = []
param workspaceId string
@description('The on-call action group of monitor.bicep: the database\'s metric alerts go there')
param actionGroupId string
@description('Point-in-time restore reaches this many days back (7 to 35); Kinward Freight approves the value (EM20-30)')
@minValue(7)
@maxValue(35)
param backupRetentionDays int = 35
@description('Weekly long-term backups, ISO 8601 (P12W, P1Y); PT0S keeps none. Records duties are Kinward Freight Legal\'s (EM20-27)')
param longTermWeeklyRetention string = 'PT0S'
@description('Data space used, in percent, past which on-call hears the same working day')
param storageAlertPercent int = 80
@description('Failed connections of one kind within 15 minutes past which on-call hears')
param connectionFailedThreshold int = 5

resource server 'Microsoft.Sql/servers@2025-01-01' = {
  name: serverName
  location: location
  tags: tags
  properties: {
    minimalTlsVersion: '1.2'
    publicNetworkAccess: 'Enabled'
    administrators: {
      administratorType: 'ActiveDirectory'
      azureADOnlyAuthentication: true
      login: adminGroupName
      sid: adminGroupObjectId
      tenantId: tenantId
      principalType: 'Group'
    }
  }
}

resource database 'Microsoft.Sql/servers/databases@2025-01-01' = {
  parent: server
  name: databaseName
  location: location
  tags: tags
  sku: {
    name: skuName
  }
  properties: {
    autoPauseDelay: autoPauseDelay
    minCapacity: json('0.5')
    requestedBackupStorageRedundancy: 'Zone'
    zoneRedundant: false
  }
}

resource shortTerm 'Microsoft.Sql/servers/databases/backupShortTermRetentionPolicies@2025-01-01' = {
  parent: database
  name: 'default'
  properties: {
    retentionDays: backupRetentionDays
    diffBackupIntervalInHours: 12
  }
}

resource longTerm 'Microsoft.Sql/servers/databases/backupLongTermRetentionPolicies@2025-01-01' = {
  parent: database
  name: 'default'
  properties: {
    weeklyRetention: longTermWeeklyRetention
  }
}

// One rule per catalog code with `source: monitor` (src/emh/obs/catalog.yaml); thresholds are MODEL defaults that
// Kinward Freight sets with on-call (EM20-20).
var metricAlerts = [
  {
    name: 'emh-sql-storage'
    code: 'sql.storage'
    severity: 2
    metric: 'storage_percent'
    aggregation: 'Maximum'
    threshold: storageAlertPercent
    window: 'PT1H'
    frequency: 'PT15M'
  }
  {
    name: 'emh-sql-connection-failed'
    code: 'sql.connection_failed'
    severity: 2
    metric: 'connection_failed'
    aggregation: 'Total'
    threshold: connectionFailedThreshold
    window: 'PT15M'
    frequency: 'PT5M'
  }
  {
    name: 'emh-sql-login-failed'
    code: 'sql.login_failed'
    severity: 2
    metric: 'connection_failed_user_error'
    aggregation: 'Total'
    threshold: connectionFailedThreshold
    window: 'PT15M'
    frequency: 'PT5M'
  }
  {
    name: 'emh-sql-deadlock'
    code: 'sql.deadlock'
    severity: 3
    metric: 'deadlock'
    aggregation: 'Total'
    threshold: 0
    window: 'PT1H'
    frequency: 'PT15M'
  }
]

resource alerts 'Microsoft.Insights/metricAlerts@2026-01-01' = [
  for a in metricAlerts: {
    name: a.name
    location: 'global'
    tags: tags
    properties: {
      description: 'The database metric ${a.metric} (${a.code})'
      severity: a.severity
      enabled: true
      scopes: [
        database.id
      ]
      evaluationFrequency: a.frequency
      windowSize: a.window
      criteria: {
        'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
        allOf: [
          {
            name: a.metric
            criterionType: 'StaticThresholdCriterion'
            metricName: a.metric
            metricNamespace: 'Microsoft.Sql/servers/databases'
            operator: 'GreaterThan'
            threshold: a.threshold
            timeAggregation: a.aggregation
          }
        ]
      }
      actions: [
        {
          actionGroupId: actionGroupId
        }
      ]
    }
  }
]

resource rules 'Microsoft.Sql/servers/firewallRules@2025-01-01' = [
  for rule in firewallRules: {
    parent: server
    name: rule.name
    properties: {
      startIpAddress: rule.start
      endIpAddress: rule.end
    }
  }
]

resource auditing 'Microsoft.Sql/servers/auditingSettings@2025-01-01' = {
  parent: server
  name: 'default'
  properties: {
    state: 'Enabled'
    isAzureMonitorTargetEnabled: true
  }
}

resource masterDb 'Microsoft.Sql/servers/databases@2025-01-01' existing = {
  parent: server
  name: 'master'
}

// The linter names 2016-09-01 as the newest GA version, but that is the older service-level resource; 2021-05-01-preview is
// the version Microsoft documents for a database's diagnostic settings.
#disable-next-line use-recent-api-versions
resource audit 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: 'emh-sql-audit'
  scope: masterDb
  properties: {
    workspaceId: workspaceId
    logs: [
      {
        category: 'SQLSecurityAuditEvents'
        enabled: true
      }
    ]
  }
}

output serverName string = server.name
output fqdn string = server.properties.fullyQualifiedDomainName
output databaseName string = database.name
