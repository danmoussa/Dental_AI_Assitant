# Deploy to Azure

Two ways. Both end with the MCP server at `https://<your app>.azurecontainerapps.io/mcp`.

- **Clicking in the portal:** follow the "Portal click by click" tab of the *ChairSide MCP on Azure Container Apps — Step by Step* doc.
- **One command (this page):** Bicep creates everything in `infra/main.bicep`.

## 1. Create everything with Bicep

```bash
az login
# Opens a browser to sign in. Use Daniel.Moussa@noblec.onmicrosoft.com.

az provider register --namespace Microsoft.App
# Turns on Container Apps for the subscription (once).

az provider register --namespace Microsoft.OperationalInsights
# Turns on Log Analytics (once).

az group create --name rg-chairside --location centralus
# Creates the resource group (the project folder in Azure).

az deployment group create --resource-group rg-chairside --template-file infra/main.bicep --parameters infra/main.parameters.json --parameters deployerPrincipalId=$(az ad signed-in-user show --query id -o tsv)
# Creates the registry, Container Apps, AI Search, Azure OpenAI (+ 2 model deployments),
# Key Vault and App Insights, and gives the app and YOU the roles needed. Takes 5-10 minutes.
# The $(...) part fills in your own Entra ID automatically.
```

If the model deployment fails with "not available", the region or model version isn't offered. Change `openAiLocation` or `chatModelVersion` in `infra/main.parameters.json` and run the last command again. Free-trial subscriptions may not be allowed to deploy models; upgrade to Pay-As-You-Go first.

Print what was created:

```bash
az deployment group show --resource-group rg-chairside --name main --query properties.outputs -o json
# Shows acrName, containerAppName, mcpUrl, searchEndpoint, openAiEndpoint. Keep this handy.
```

## 2. Let GitHub deploy (passwordless OIDC)

```bash
APP_ID=$(az ad app create --display-name gh-chairside-deploy --query appId -o tsv)
# Creates an identity for GitHub in Entra ID and saves its id.

az ad sp create --id $APP_ID
# Creates its service principal (the "account" Azure grants roles to).

az role assignment create --assignee $APP_ID --role Contributor --scope $(az group show --name rg-chairside --query id -o tsv)
# Lets GitHub change things only inside rg-chairside.

az ad app federated-credential create --id $APP_ID --parameters '{"name":"github-main","issuer":"https://token.actions.githubusercontent.com","subject":"repo:danmoussa/Dental_AI_Assitant:environment:production","audiences":["api://AzureADTokenExchange"]}'
# Trusts GitHub tokens only from this repo's "production" environment (used by deploy.yml).

gh secret set AZURE_CLIENT_ID --repo danmoussa/Dental_AI_Assitant --body "$APP_ID"
gh secret set AZURE_TENANT_ID --repo danmoussa/Dental_AI_Assitant --body "$(az account show --query tenantId -o tsv)"
gh secret set AZURE_SUBSCRIPTION_ID --repo danmoussa/Dental_AI_Assitant --body "$(az account show --query id -o tsv)"
# Stores the three IDs as encrypted repo secrets (IDs, not passwords).

gh variable set ACR_NAME --repo danmoussa/Dental_AI_Assitant --body "$(az deployment group show -g rg-chairside -n main --query properties.outputs.acrName.value -o tsv)"
gh variable set CONTAINER_APP_NAME --repo danmoussa/Dental_AI_Assitant --body dental-mcp
gh variable set RESOURCE_GROUP --repo danmoussa/Dental_AI_Assitant --body rg-chairside
# Plain settings the workflow reads. Until ACR_NAME is set, the deploy workflow is skipped.
```

Then on github.com: **Settings → Environments → production → Required reviewers → add yourself**. Now every deploy waits for your approval (an approval gate).

Push to `main` (or **Actions → Deploy MCP server → Run workflow**) and watch it build and deploy.

## 3. Fill the search index and switch to Azure search

```bash
cp .env.example .env
# Makes your local settings file. Open it and paste SEARCH_ENDPOINT and AZURE_OPENAI_ENDPOINT from step 1.

pip install -e ".[azure]"
# Installs the Azure libraries.

set -a; source .env; set +a
# Loads the .env values into this terminal.

python -m chairside.knowledge.ingest
# Chunks, embeds and uploads the protocols to Azure AI Search.

az containerapp update --name dental-mcp --resource-group rg-chairside --set-env-vars CHAIRSIDE_KNOWLEDGE_BACKEND=azure
# Tells the running server to search Azure AI Search instead of its built-in copy.
```

## 4. Test it

```bash
curl https://$(az containerapp show -n dental-mcp -g rg-chairside --query properties.configuration.ingress.fqdn -o tsv)/health
# Expect {"status":"healthy",...}
```

Then use the MCP Inspector with the `/mcp` URL (README, Option 1).

## 5. Require sign-in (do this before using real office documents)

Portal: **dental-mcp → Authentication → Add identity provider → Microsoft → Create new app registration → Current tenant only → Require authentication → HTTP 401 → Add.** Clients must then send an Entra ID token. Details: the "Portal click by click" tab, Part 6.

## Environments and ALM (what to say for Power Platform / enterprise roles)

Production setups use separate Dev / Test / Prod resource groups (or subscriptions), one Bicep file with a parameters file per environment, PR checks on every change, and the `production` GitHub environment's approval gate before Prod. Copilot Studio and Dataverse parts move between Power Platform environments as managed solutions.
