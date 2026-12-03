// MODEL parameters for prod (RFC 2606 addresses, invented IDs). Kinward Freight IT replaces every value before a deployment.
using '../main.bicep'

param environment = 'prod'
param mailboxes = {
  'OCEAN-IMPORT-HOU01': '7f3c2b1a-0d4e-4f5a-8b6c-1d2e3f4a5b6c'
}
param controlMailboxes = {
  'CONTROL-HOU01': '11111111-2222-4333-8444-555555555555'
}
param sqlAdminGroupName = 'MODEL-emh-sql-admins-prod'
param sqlAdminGroupObjectId = '00000000-0000-4000-8000-000000000003'
param sqlFirewallRules = []
param storageDefaultAction = 'Allow'
param alertEmail = 'emh-oncall-prod@kinward-model.example.org'
param backlogThreshold = 25
