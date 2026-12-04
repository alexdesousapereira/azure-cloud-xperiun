# Pipeline Azure Bike Store

Conversão dos notebooks para scripts Python executáveis na ordem:
Landing → Bronze → Silver → Gold.

## Preparação

```bash
pip install -r requirements.txt
```

Copie `.env.example` para `.env` e preencha as credenciais do Azure.

## Execução completa

```bash
python main.py --data-dir "C:\\caminho\\para\\dados"
```

Caso os CSVs já estejam em `landing/bike_store`:

```bash
python main.py --skip-landing
```

Cada etapa também pode ser executada individualmente, por exemplo:

```bash
python ingest_silver.py
```

## Publicação no Azure (agendada)

O projeto está preparado para um **Azure Container Apps Job**, executado todos
os dias às **06:00 no horário de Brasília** (`0 9 * * *` em UTC).

Pré-requisitos:

- Azure CLI instalada e autenticada (`az login`);
- **Docker Desktop instalado e em execução** — o script builda a imagem
  localmente (`docker build` + `docker push`). Assinaturas novas/gratuitas do
  Azure costumam bloquear o build remoto via ACR Tasks (`az acr build`) com o
  erro `TasksOperationsNotAllowed`, por isso o build local é usado;
- os CSVs já devem existir em `landing/bike_store` no Data Lake;
- o Service Principal precisa de acesso aos containers Landing, Bronze, Silver e Gold;
- o arquivo `.env` (na raiz do projeto) preenchido com as 5 variáveis do Storage.

O PowerShell bloqueia scripts `.ps1` não assinados por padrão. Se aparecer o
erro `não está assinado digitalmente`, rode com bypass apenas para essa
execução (não altera a política do sistema):

```powershell
powershell -ExecutionPolicy Bypass -File .\deploy_azure.ps1 -AcrName "acrseunomeunico"
```

Antes de rodar, carregue as variáveis do `.env` na sessão do PowerShell:

```powershell
Get-Content ".env" | ForEach-Object {
    if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$' -and $_ -notmatch '^\s*#') {
        [Environment]::SetEnvironmentVariable($matches[1], $matches[2].Trim('"').Trim("'"), "Process")
    }
}
```

Escolha um nome globalmente exclusivo, contendo apenas letras e números, para o ACR:

```powershell
.\deploy_azure.ps1 -AcrName "acrseunomeunico"
```

O script cria/atualiza: resource group, ACR, imagem `bike-pipeline:latest`
(build local), Container Apps Environment e o job agendado.

Teste a execução sem esperar o horário agendado:

```powershell
az containerapp job start --name job-bike-pipeline --resource-group rg-bike-pipeline
```

Consulte o histórico:

```powershell
az containerapp job execution list --name job-bike-pipeline --resource-group rg-bike-pipeline -o table
```
