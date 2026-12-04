param(
    [string]$ResourceGroup = "rg-bike-pipeline",
    [string]$Location = "brazilsouth",
    [Parameter(Mandatory = $true)]
    [string]$AcrName,
    [string]$EnvironmentName = "cae-bike-pipeline",
    [string]$JobName = "job-bike-pipeline"
)

$ErrorActionPreference = "Stop"

function Require-EnvironmentVariable([string]$Name) {
    $Value = [Environment]::GetEnvironmentVariable($Name)
    if ([string]::IsNullOrWhiteSpace($Value)) {
        throw "Variável obrigatória não definida: $Name"
    }
    return $Value
}

$StorageAccount = Require-EnvironmentVariable "AZURE_STORAGE_ACCOUNT_NAME"
$StorageKey = Require-EnvironmentVariable "AZURE_STORAGE_ACCESS_KEY"
$ClientId = Require-EnvironmentVariable "AZURE_STORAGE_CLIENT_ID"
$ClientSecret = Require-EnvironmentVariable "AZURE_STORAGE_CLIENT_SECRET"
$TenantId = Require-EnvironmentVariable "AZURE_STORAGE_TENANT_ID"

az account show --output none
if ($LASTEXITCODE -ne 0) { throw "Execute 'az login' antes do deploy." }

az extension add --name containerapp --upgrade --yes --output none
az provider register --namespace Microsoft.App --wait
az provider register --namespace Microsoft.OperationalInsights --wait

az group create --name $ResourceGroup --location $Location --output none
az acr create `
    --name $AcrName `
    --resource-group $ResourceGroup `
    --location $Location `
    --sku Basic `
    --admin-enabled true `
    --output none

$RegistryServer = az acr show --name $AcrName --query loginServer --output tsv
$RegistryUser = az acr credential show --name $AcrName --query username --output tsv
$RegistryPassword = az acr credential show --name $AcrName --query passwords[0].value --output tsv

# Build local em vez de "az acr build" (ACR Tasks bloqueado nesta assinatura)
docker version --format '{{.Server.Version}}' | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Docker Desktop nao esta rodando. Abra o Docker Desktop e tente novamente." }

az acr login --name $AcrName
if ($LASTEXITCODE -ne 0) { throw "Falha no 'az acr login' no ACR." }

docker build -t "$RegistryServer/bike-pipeline:latest" .
if ($LASTEXITCODE -ne 0) { throw "Falha no 'docker build'." }

docker push "$RegistryServer/bike-pipeline:latest"
if ($LASTEXITCODE -ne 0) { throw "Falha no 'docker push'." }

az containerapp env create `
    --name $EnvironmentName `
    --resource-group $ResourceGroup `
    --location $Location `
    --output none

# O cron do Container Apps usa UTC. 09:00 UTC = 06:00 em Brasília.
az containerapp job create `
    --name $JobName `
    --resource-group $ResourceGroup `
    --environment $EnvironmentName `
    --trigger-type Schedule `
    --cron-expression "0 9 * * *" `
    --replica-timeout 3600 `
    --replica-retry-limit 1 `
    --parallelism 1 `
    --replica-completion-count 1 `
    --image "$RegistryServer/bike-pipeline:latest" `
    --cpu 1.0 `
    --memory 2Gi `
    --registry-server $RegistryServer `
    --registry-username $RegistryUser `
    --registry-password $RegistryPassword `
    --secrets `
        "storage-access-key=$StorageKey" `
        "storage-client-secret=$ClientSecret" `
    --env-vars `
        "AZURE_STORAGE_ACCOUNT_NAME=$StorageAccount" `
        "AZURE_STORAGE_ACCESS_KEY=secretref:storage-access-key" `
        "AZURE_STORAGE_CLIENT_ID=$ClientId" `
        "AZURE_STORAGE_CLIENT_SECRET=secretref:storage-client-secret" `
        "AZURE_STORAGE_TENANT_ID=$TenantId" `
    --output none

Write-Host "Deploy concluído: $JobName"
Write-Host "Agendamento: todos os dias às 06:00 (Brasília)."
Write-Host "Teste manual: az containerapp job start --name $JobName --resource-group $ResourceGroup"
