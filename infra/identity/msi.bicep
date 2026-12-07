targetScope = 'resourceGroup'

param region string = resourceGroup().location
param msiNname string

resource msi 'Microsoft.ManagedIdentity/userAssignedIdentities@2025-05-31-preview' = {
  location: region
  name: msiNname
}
