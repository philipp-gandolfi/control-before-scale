// Azure Monitor (Design 5.9): the workspace, Application Insights with Entra-only ingestion, and the alert rules.
// The package raises an alarm as a log record with body `alarm` and the fields alarm.code, alarm.severity and a key
// (src/emh/obs/alarms.py); one rule per severity turns those into alerts: severities 1 and 2 on every record, a notice
// (3) when one code repeats more than `noticeThreshold` times within an hour (G-F63). Three alarms come from here alone:
// `outage` (the delta timer has not reported for 15 minutes), `backlog.over_threshold` (the outbox's held rows) and
// `queue.dead_letter` (Service Bus's own metric of the wake-up queue). The database's metric alerts (`sql.*`) live in
// sql.bicep, beside the database, and go to the same action group. Since C6 v2, while the page worker is on, two more:
// `deadline.silent` and `scorecard.silent`, when the deadline or the scorecard sweeper has not reported (EM22 G-F86).
// A workspace transformation strips the query from request URLs before they are stored: Graph's `validationToken`
// arrives in the query, and the Functions host records requests outside V2's redaction (G-F67).
param workspaceName string
param componentName string
param location string
param tags object
param runtimePrincipalId string
@description('Where alerts go: the on-call address of Kinward Freight IT (MODEL in the examples)')
param alertEmail string
param backlogThreshold int = 50
param noticeThreshold int = 20
param serviceBusId string
param retentionDays int = 30
@description('Whether the page worker and its sweepers are meant to run: then their silence alerts')
param pageWorker bool = false

var metricsPublisher = '3913510d-42f4-4e42-8a64-420c390055eb'

resource workspace 'Microsoft.OperationalInsights/workspaces@2025-07-01' = {
  name: workspaceName
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: retentionDays
  }
}

resource component 'Microsoft.Insights/components@2020-02-02' = {
  name: componentName
  location: location
  tags: tags
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: workspace.id
    DisableLocalAuth: true
    IngestionMode: 'LogAnalytics'
  }
}

resource publisher 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(component.id, runtimePrincipalId, metricsPublisher)
  scope: component
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', metricsPublisher)
    principalId: runtimePrincipalId
    principalType: 'ServicePrincipal'
  }
}

resource oncall 'Microsoft.Insights/actionGroups@2023-01-01' = {
  name: 'ag-emh-oncall'
  location: 'global'
  tags: tags
  properties: {
    groupShortName: 'emhoncall'
    enabled: true
    emailReceivers: [
      {
        name: 'oncall'
        emailAddress: alertEmail
        useCommonAlertSchema: true
      }
    ]
  }
}

var severities = [
  {
    severity: 1
    window: 'PT5M'
    frequency: 'PT5M'
    threshold: 0
  }
  {
    severity: 2
    window: 'PT5M'
    frequency: 'PT5M'
    threshold: 0
  }
  {
    severity: 3
    window: 'PT1H'
    frequency: 'PT15M'
    threshold: noticeThreshold
  }
]

resource alarms 'Microsoft.Insights/scheduledQueryRules@2026-03-01' = [
  for level in severities: {
    name: 'emh-alarm-severity-${level.severity}'
    location: location
    tags: tags
    properties: {
      displayName: 'EMH alarm, severity ${level.severity}'
      severity: level.severity
      enabled: true
      scopes: [
        workspace.id
      ]
      evaluationFrequency: level.frequency
      windowSize: level.window
      criteria: {
        allOf: [
          {
            query: 'AppTraces | where Message == "alarm" and tostring(Properties["alarm.severity"]) == "${level.severity}" | extend code = tostring(Properties["alarm.code"])'
            timeAggregation: 'Count'
            dimensions: [
              {
                name: 'code'
                operator: 'Include'
                values: [
                  '*'
                ]
              }
            ]
            operator: 'GreaterThan'
            threshold: level.threshold
            failingPeriods: {
              numberOfEvaluationPeriods: 1
              minFailingPeriodsToAlert: 1
            }
          }
        ]
      }
      actions: {
        actionGroups: [
          oncall.id
        ]
      }
    }
  }
]

// Before a request is stored, its URL loses the query and a property bag that names the validation token is emptied.
// AppRequests and AppTraces support ingestion-time transformations; the KQL uses only functions transformations allow.
resource transforms 'Microsoft.Insights/dataCollectionRules@2024-03-11' = {
  name: 'dcr-${workspaceName}-transforms'
  location: location
  tags: tags
  kind: 'WorkspaceTransforms'
  properties: {
    destinations: {
      logAnalytics: [
        {
          name: 'workspace'
          workspaceResourceId: workspace.id
        }
      ]
    }
    dataFlows: [
      {
        streams: [
          'Microsoft-Table-AppRequests'
        ]
        destinations: [
          'workspace'
        ]
        transformKql: 'source | extend Url = iif(indexof(Url, "?") >= 0, substring(Url, 0, indexof(Url, "?")), Url) | extend Properties = iif(tostring(Properties) contains "validationToken", parse_json("{}"), Properties)'
      }
      {
        streams: [
          'Microsoft-Table-AppTraces'
        ]
        destinations: [
          'workspace'
        ]
        transformKql: 'source | extend Message = iif(Message contains "validationToken", "[redacted: a validation token]", Message) | extend Properties = iif(tostring(Properties) contains "validationToken", parse_json("{}"), Properties)'
      }
    ]
  }
}

module transformsLink 'workspace-transforms.bicep' = {
  name: 'workspace-transforms'
  params: {
    workspaceName: workspaceName
    location: location
    tags: tags
    retentionDays: retentionDays
    transformsId: transforms.id
  }
}

resource outage 'Microsoft.Insights/scheduledQueryRules@2026-03-01' = {
  name: 'emh-alarm-outage'
  location: location
  tags: tags
  properties: {
    displayName: 'EMH outage: the delta timer has not reported for 15 minutes'
    severity: 1
    enabled: true
    scopes: [
      workspace.id
    ]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT15M'
    criteria: {
      allOf: [
        {
          query: 'AppTraces | where Message == "timer.done"'
          timeAggregation: 'Count'
          operator: 'LessThan'
          threshold: 1
          failingPeriods: {
            numberOfEvaluationPeriods: 1
            minFailingPeriodsToAlert: 1
          }
        }
      ]
    }
    actions: {
      actionGroups: [
        oncall.id
      ]
    }
  }
}

var silences = [
  {
    name: 'emh-alarm-deadlines-silent'
    display: 'EMH deadline.silent: the deadline sweeper has not reported for 15 minutes'
    message: 'deadlines.done'
    window: 'PT15M'
    frequency: 'PT5M'
  }
  {
    name: 'emh-alarm-scorecard-silent'
    display: 'EMH scorecard.silent: the scorecard sweeper has not reported for 30 minutes'
    message: 'scorecard.done'
    window: 'PT30M'
    frequency: 'PT10M'
  }
]

resource silent 'Microsoft.Insights/scheduledQueryRules@2026-03-01' = [for s in silences: if (pageWorker) {
  name: s.name
  location: location
  tags: tags
  properties: {
    displayName: s.display
    severity: 2
    enabled: true
    scopes: [
      workspace.id
    ]
    evaluationFrequency: s.frequency
    windowSize: s.window
    criteria: {
      allOf: [
        {
          query: 'AppTraces | where Message == "${s.message}"'
          timeAggregation: 'Count'
          operator: 'LessThan'
          threshold: 1
          failingPeriods: {
            numberOfEvaluationPeriods: 1
            minFailingPeriodsToAlert: 1
          }
        }
      ]
    }
    actions: {
      actionGroups: [
        oncall.id
      ]
    }
  }
}]

resource backlog 'Microsoft.Insights/scheduledQueryRules@2026-03-01' = {
  name: 'emh-alarm-backlog'
  location: location
  tags: tags
  properties: {
    displayName: 'EMH backlog over threshold: held rows in the outbox'
    severity: 2
    enabled: true
    scopes: [
      workspace.id
    ]
    evaluationFrequency: 'PT15M'
    windowSize: 'PT15M'
    criteria: {
      allOf: [
        {
          query: 'AppMetrics | where Name == "emh.outbox.held"'
          timeAggregation: 'Maximum'
          metricMeasureColumn: 'Max'
          operator: 'GreaterThan'
          threshold: backlogThreshold
          failingPeriods: {
            numberOfEvaluationPeriods: 1
            minFailingPeriodsToAlert: 1
          }
        }
      ]
    }
    actions: {
      actionGroups: [
        oncall.id
      ]
    }
  }
}

resource deadLetters 'Microsoft.Insights/metricAlerts@2026-01-01' = {
  name: 'emh-wake-dead-letters'
  location: 'global'
  tags: tags
  properties: {
    description: 'A wake-up was dead-lettered on the wake queue'
    severity: 2
    enabled: true
    scopes: [
      serviceBusId
    ]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT15M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'deadletters'
          criterionType: 'StaticThresholdCriterion'
          metricName: 'DeadletteredMessages'
          metricNamespace: 'Microsoft.ServiceBus/namespaces'
          dimensions: [
            {
              name: 'EntityName'
              operator: 'Include'
              values: [
                'wake'
              ]
            }
          ]
          operator: 'GreaterThan'
          threshold: 0
          timeAggregation: 'Maximum'
        }
      ]
    }
    actions: [
      {
        actionGroupId: oncall.id
      }
    ]
  }
}

output workspaceId string = workspace.id
output actionGroupId string = oncall.id
output componentId string = component.id
output connectionString string = component.properties.ConnectionString
