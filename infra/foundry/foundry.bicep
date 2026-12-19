targetScope = 'resourceGroup'

param azureRegion string = resourceGroup().location
param foundryAccountName string
param foundryProjectName string
param foundryUamiId string
param disableLocalAuth bool = true
param foundryModelDeploymentName string
param foundryProviderName string
param foundryModelName string
param foundryModelVersion string
param deploymentSkuName string = 'GlobalStandard'
param deploymentCapacity int = 10

resource foundryAccnt 'Microsoft.CognitiveServices/accounts@2026-11-15-preview' = {
  name: foundryAccountName
  location: azureRegion
  kind: 'AIServices'
  sku: {
    name: 'S0'
  }
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${foundryUamiId}': {}
    }
  }
  properties: {
    allowProjectManagement: true
    customSubDomainName: toLower(foundryAccountName)
    disableLocalAuth: disableLocalAuth
    defaultProject: foundryProjectName
    publicNetworkAccess: 'Disabled'
    networkAcls: {
      defaultAction: 'Allow'
      virtualNetworkRules: []
      ipRules: []
    }

  }
}

resource foundryProject 'Microsoft.CognitiveServices/accounts/projects@2026-11-15-preview' = {
  parent: foundryAccnt
  name: foundryProjectName
  location: azureRegion
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    displayName: foundryProjectName
  }
}

resource foundryModelDeployment 'Microsoft.CognitiveServices/accounts/deployments@2026-11-15-preview' = {
  parent: foundryAccnt
  name: foundryModelDeploymentName
  sku: {
    name: deploymentSkuName
    capacity: deploymentCapacity
  }
  properties: {
    model: {
      format: foundryProviderName
      name: foundryModelName
      version: foundryModelVersion
    }
  }
  dependsOn: [
    foundryProject
  ]
}
