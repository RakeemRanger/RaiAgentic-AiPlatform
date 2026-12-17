targetScope = 'resourceGroup'


param azureRegion string = resourceGroup().location
param foundryAccountName string
param foundryProjectName string
param foundryUamiId string
param disableLocalAuth bool
param foundryModelDeploymentName string
param foundryProviderName string
param foundryModelName string
param foundryModelVersion string
param deploymentSkuName string
param deploymentCapacity int
param foundryUamiName string

module uami 'identity/uami.bicep' = {
  params:{
    foundryUamiName: foundryUamiName
    region: azureRegion
  }
}

module foundry 'foundry/foundry.bicep' = {
  params:{
    foundryAccountName: foundryAccountName
    foundryModelDeploymentName: foundryModelDeploymentName
    foundryModelName: foundryModelName
    foundryModelVersion: foundryModelVersion
    foundryProjectName: foundryProjectName
    foundryProviderName: foundryProviderName
    foundryUamiId: foundryUamiId
    deploymentCapacity: deploymentCapacity
    deploymentSkuName: deploymentSkuName
    disableLocalAuth: disableLocalAuth
  }
}
