targetScope = 'resourceGroup'

param foundryUamiName string
param region string = resourceGroup().location


resource uami 'Microsoft.ManagedIdentity/userAssignedIdentities@2025-05-31-preview' = {
  location: region
  name: foundryUamiName
}

output uamiId string = uami.id
