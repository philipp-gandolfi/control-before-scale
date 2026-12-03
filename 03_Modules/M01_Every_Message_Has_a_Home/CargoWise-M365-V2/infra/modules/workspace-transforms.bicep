// Links the workspace transformation DCR to the workspace (monitor.bicep). The workspace is declared again with the
// same properties as in monitor.bicep and the one property that needs the DCR, which needs the workspace (G-F67).
param workspaceName string
param location string
param tags object
param retentionDays int
param transformsId string

resource workspace 'Microsoft.OperationalInsights/workspaces@2025-07-01' = {
  name: workspaceName
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: retentionDays
    defaultDataCollectionRuleResourceId: transformsId
  }
}
