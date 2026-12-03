// The Function app on Flex Consumption (ADR-003, Design 5.8): Linux, Python 3.13, one always-ready instance for the
// HTTP group (webhook and lifecycle endpoint), the package from a blob container read with the runtime identity. Every connection uses that identity; no
// key and no connection string with a key is set. The page worker and the sweeper stay switched off until the SQL
// store on Azure SQL is wired (O16, O28).
param planName string
param appName string
param location string
param tags object
param identityId string
param identityClientId string
param storageName string
param storageBlobEndpoint string
param deploymentContainer string
param serviceBusNamespace string
param keyVaultName string
param monitorConnection string
param tenantId string
@description('Business code to directory object ID of each pilot mailbox')
param mailboxes object
@description('Comma-separated business codes of frozen mailboxes (M26). The app setting can be changed at once, but every deployment sets it to this value, so a freeze that must last goes here too (EM18-10).')
param frozen string = ''
@description('Mailboxes outside the pilot, business code to directory object ID: the deny half of the RBAC probe (T3)')
param controlMailboxes object = {}
@description('True while a rotation of the clientState secret runs: the app also reads Key Vault secret emh-client-state-previous (runbook, The clientState secret)')
param clientStatePrevious bool = false
@description('The SQL store (C5 v3, O16): the server\'s name in DNS and the database')
param sqlServer string
param sqlDatabase string
@description('The folder of Kinward Freight\'s receiving configuration in the app package (emh.app.worker.FILES); empty until it is there')
param receivingDir string = ''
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
@description('Switch on the page worker and the sweeper only after the CI job sql-server, the tenant tests of ACCEPTANCE.md and Kinward Freight\'s receiving configuration')
param pageWorker bool = false
param maximumInstanceCount int = 40
param instanceMemoryMB int = 2048

resource plan 'Microsoft.Web/serverfarms@2025-03-01' = {
  name: planName
  location: location
  tags: tags
  kind: 'functionapp'
  sku: {
    name: 'FC1'
    tier: 'FlexConsumption'
  }
  properties: {
    reserved: true
  }
}

resource site 'Microsoft.Web/sites@2025-03-01' = {
  name: appName
  location: location
  tags: tags
  kind: 'functionapp,linux'
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${identityId}': {}
    }
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    keyVaultReferenceIdentity: identityId
    siteConfig: {
      minTlsVersion: '1.2'
      ftpsState: 'Disabled'
      http20Enabled: true
    }
    functionAppConfig: {
      deployment: {
        storage: {
          type: 'blobContainer'
          value: '${storageBlobEndpoint}${deploymentContainer}'
          authentication: {
            type: 'UserAssignedIdentity'
            userAssignedIdentityResourceId: identityId
          }
        }
      }
      scaleAndConcurrency: {
        maximumInstanceCount: maximumInstanceCount
        instanceMemoryMB: instanceMemoryMB
        // Flex Consumption scales every HTTP function as one group, `http`; `function:<name>` is for the others (G-F62)
        alwaysReady: [
          {
            name: 'http'
            instanceCount: 1
          }
        ]
      }
      runtime: {
        name: 'python'
        version: '3.13'
      }
    }
  }
}

var previousSecret = clientStatePrevious
  ? {
      EMH_CLIENT_STATE_SECRET_PREVIOUS: '@Microsoft.KeyVault(VaultName=${keyVaultName};SecretName=emh-client-state-previous)'
    }
  : {}

resource settings 'Microsoft.Web/sites/config@2025-03-01' = {
  parent: site
  name: 'appsettings'
  properties: union({
    AzureWebJobsStorage__accountName: storageName
    AzureWebJobsStorage__credential: 'managedidentity'
    AzureWebJobsStorage__clientId: identityClientId
    SERVICEBUS__fullyQualifiedNamespace: serviceBusNamespace
    SERVICEBUS__credential: 'managedidentity'
    SERVICEBUS__clientId: identityClientId
    AZURE_CLIENT_ID: identityClientId
    APPLICATIONINSIGHTS_CONNECTION_STRING: monitorConnection
    APPLICATIONINSIGHTS_AUTHENTICATION_STRING: 'ClientId=${identityClientId};Authorization=AAD'
    APPLICATIONINSIGHTS_STATSBEAT_DISABLED_ALL: 'true'
    EMH_TENANT_ID: tenantId
    EMH_MAILBOXES: string(mailboxes)
    EMH_FROZEN: frozen
    EMH_CONTROL_MAILBOXES: string(controlMailboxes)
    EMH_CLIENT_STATE_SECRET: '@Microsoft.KeyVault(VaultName=${keyVaultName};SecretName=emh-client-state)'
    EMH_PUBLIC_URL: 'https://${site.properties.defaultHostName}'
    EMH_WAKE_QUEUE: 'wake'
    EMH_SQL_SERVER: sqlServer
    EMH_SQL_DATABASE: sqlDatabase
    EMH_RECEIVING_DIR: receivingDir
    EMH_MODE: mode
    EMH_WRITERS: writers
    EMH_STAGES: stages
    EMH_SCORECARD_DRIVE: scorecardDrive
    EMH_PAGE_WORKER: pageWorker ? 'true' : 'false'
    'AzureWebJobs.delta_page_worker.Disabled': pageWorker ? 'false' : 'true'
    'AzureWebJobs.outbox_sweeper.Disabled': pageWorker ? 'false' : 'true'
    'AzureWebJobs.deadline_sweeper.Disabled': pageWorker ? 'false' : 'true'
    'AzureWebJobs.scorecard_sweeper.Disabled': pageWorker ? 'false' : 'true'
  }, previousSecret)
}

output name string = site.name
output hostName string = site.properties.defaultHostName
