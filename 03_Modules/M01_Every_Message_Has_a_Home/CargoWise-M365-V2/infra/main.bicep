// Every Message Has a Home, V2: the Azure resources of one environment (Design 0.4, 5.8; Engineering Standard 2). C5.
// Deploy into a resource group: az deployment group what-if (an artifact of release.yml), then deploy.yml, which a person
// starts and approves. Nothing here holds a secret.
targetScope = 'resourceGroup'

@allowed([
  'dev'
  'test'
  'prod'
])
param environment string
param location string = resourceGroup().location
@description('Short name in every resource name')
@minLength(3)
@maxLength(8)
param prefix string = 'emh'
param tenantId string = subscription().tenantId
@description('Business code to directory object ID of each pilot mailbox (shared mailboxes only in the pilot)')
param mailboxes object
param frozen string = ''
@description('Mailboxes outside the pilot for the deny half of the RBAC probe (T3); without one the probe fails (G-F65)')
param controlMailboxes object = {}
param sqlAdminGroupName string
param sqlAdminGroupObjectId string
param sqlFirewallRules array = []
@description('Point-in-time restore window of the database in days (7 to 35); Kinward Freight approves it (EM20-30)')
@minValue(7)
@maxValue(35)
param sqlBackupRetentionDays int = 35
@description('Weekly long-term backups (ISO 8601, PT0S for none); Kinward Freight Legal decides (EM20-27, EM20-29)')
param sqlLongTermWeeklyRetention string = 'PT0S'
@description('Deny needs virtual network integration and private endpoints, which C5 does not build (O29, EM18-01)')
@allowed([
  'Allow'
])
param storageDefaultAction string = 'Allow'
param alertEmail string
param backlogThreshold int = 50
@description('A notice (severity 3) alerts when one code repeats more often than this within an hour (G-F63)')
param noticeThreshold int = 20
@description('True while a rotation of the clientState secret runs (runbook, The clientState secret)')
param clientStatePrevious bool = false
@allowed([
  'report'
  'shadow'
  'limited'
  'write'
])
@description('limited and write need a tenant-tested writer in writers (C7); the app refuses them otherwise')
param mode string = 'report'
@description('The effects whose writer passed its tenant test, comma-separated (docs/tenant-tests.md); empty: none (C7)')
param writers string = ''
@description('The limited stages switched on, comma-separated: L1 categories, L2 drafts, L3 folders and moves (C7)')
param stages string = ''
@description('The drive ID of the library the scorecard page goes to; needed with scorecard.publish in writers (C7)')
param scorecardDrive string = ''
@description('The folder of Kinward Freight\'s receiving configuration in the app package; empty until it is there')
param receivingDir string = ''
@description('Switch on the page worker and the sweeper (C5 v3) only after the CI job sql-server and the tenant tests have passed')
param pageWorker bool = false

var suffix = '${prefix}-${environment}'
var compact = toLower(replace('${prefix}${environment}${uniqueString(resourceGroup().id)}', '-', ''))
var tags = {
  system: 'every-message-has-a-home'
  environment: environment
  increment: 'C5'
}

module identity 'modules/identity.bicep' = {
  name: 'identity'
  params: {
    name: 'id-${suffix}-runtime'
    location: location
    tags: tags
  }
}

module monitor 'modules/monitor.bicep' = {
  name: 'monitor'
  params: {
    workspaceName: 'log-${suffix}'
    componentName: 'appi-${suffix}'
    location: location
    tags: tags
    runtimePrincipalId: identity.outputs.principalId
    alertEmail: alertEmail
    backlogThreshold: backlogThreshold
    noticeThreshold: noticeThreshold
    serviceBusId: servicebus.outputs.id
    pageWorker: pageWorker
  }
}

module storage 'modules/storage.bicep' = {
  name: 'storage'
  params: {
    name: take('st${compact}', 24)
    location: location
    tags: tags
    runtimePrincipalId: identity.outputs.principalId
    defaultAction: storageDefaultAction
  }
}

module servicebus 'modules/servicebus.bicep' = {
  name: 'servicebus'
  params: {
    name: 'sb-${suffix}-${uniqueString(resourceGroup().id)}'
    location: location
    tags: tags
    runtimePrincipalId: identity.outputs.principalId
  }
}

module vault 'modules/keyvault.bicep' = {
  name: 'keyvault'
  params: {
    name: take('kv${compact}', 24)
    location: location
    tags: tags
    tenantId: tenantId
    runtimePrincipalId: identity.outputs.principalId
  }
}

module sql 'modules/sql.bicep' = {
  name: 'sql'
  params: {
    serverName: 'sql-${suffix}-${uniqueString(resourceGroup().id)}'
    databaseName: 'emh'
    location: location
    tags: tags
    adminGroupName: sqlAdminGroupName
    adminGroupObjectId: sqlAdminGroupObjectId
    tenantId: tenantId
    firewallRules: sqlFirewallRules
    workspaceId: monitor.outputs.workspaceId
    actionGroupId: monitor.outputs.actionGroupId
    backupRetentionDays: sqlBackupRetentionDays
    longTermWeeklyRetention: sqlLongTermWeeklyRetention
  }
}

module functions 'modules/functions.bicep' = {
  name: 'functions'
  params: {
    planName: 'asp-${suffix}'
    appName: 'func-${suffix}-${uniqueString(resourceGroup().id)}'
    location: location
    tags: tags
    identityId: identity.outputs.id
    identityClientId: identity.outputs.clientId
    storageName: storage.outputs.name
    storageBlobEndpoint: storage.outputs.blobEndpoint
    deploymentContainer: storage.outputs.deploymentContainer
    serviceBusNamespace: servicebus.outputs.fullyQualifiedNamespace
    keyVaultName: vault.outputs.name
    monitorConnection: monitor.outputs.connectionString
    tenantId: tenantId
    mailboxes: mailboxes
    frozen: frozen
    controlMailboxes: controlMailboxes
    clientStatePrevious: clientStatePrevious
    sqlServer: sql.outputs.fqdn
    sqlDatabase: sql.outputs.databaseName
    receivingDir: receivingDir
    mode: mode
    writers: writers
    stages: stages
    scorecardDrive: scorecardDrive
    pageWorker: pageWorker
  }
}

output functionApp string = functions.outputs.name
output functionHost string = functions.outputs.hostName
output sqlServer string = sql.outputs.serverName
output keyVault string = vault.outputs.name
