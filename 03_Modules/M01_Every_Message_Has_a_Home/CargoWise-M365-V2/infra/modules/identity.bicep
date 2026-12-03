// The runtime identity of the Function app (Design 0.6, Appendix B). The deployment identity is the GitHub OIDC
// application that IT registers; the report identity comes with the scorecard in C6.
@description('Name of the user-assigned identity')
param name string
param location string
param tags object

resource runtime 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' = {
  name: name
  location: location
  tags: tags
}

output id string = runtime.id
output principalId string = runtime.properties.principalId
output clientId string = runtime.properties.clientId
output name string = runtime.name
