targetScope = 'resourceGroup'

param foundryName string
param region string = resourceGroup().location
param uamiId string
param foundryProjectName string
param modelDeploymentName string

resource foundryAccount 'Microsoft.CognitiveServices/accounts@2026-09-15-preview' = {
  name: foundryName
  location: region
  sku: {
    name: 'S0'
  }
  kind: 'OpenAI'
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${uamiId}': {}
    }
  }
  properties: {
    disableLocalAuth: true
    restrictOutboundNetworkAccess: true
    dynamicThrottlingEnabled: true
    publicNetworkAccess: 'Disabled'
  }
}

resource foundryProject 'Microsoft.CognitiveServices/accounts/projects@2026-09-15-preview' = {
  name: foundryProjectName
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${uamiId}': {}
    }
  }
  parent: foundryAccount
  properties: {
    displayName: foundryProjectName
  }
}

resource modelDeployment 'Microsoft.CognitiveServices/accounts/deployments@2026-09-15-preview' = {
  name: modelDeploymentName
  parent: foundryAccount
  properties: {
    model: {
      format: 'OpenAI'
      name: 'gpt'
    }
    
  }
}
