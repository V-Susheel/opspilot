locals {
  rg_name     = "rg-opspilot-dev"
  ai_name     = "opspilot-ai-${var.suffix}"
  search_name = "opspilot-search-${var.suffix}"
  acr_name    = "acropspilot${var.suffix}" # registry names allow letters and digits only
  aks_name    = "aks-opspilot-${var.suffix}"

  tags = {
    project    = "opspilot"
    env        = "dev"
    managed_by = "terraform"
  }
}

# 1. Resource group: the folder for everything below
resource "azurerm_resource_group" "rg" {
  name     = local.rg_name
  location = var.location
  tags     = local.tags
}

# 2. Foundry resource (kind AIServices): hosts the model deployments
resource "azurerm_cognitive_account" "ai" {
  name                       = local.ai_name
  location                   = azurerm_resource_group.rg.location
  resource_group_name        = azurerm_resource_group.rg.name
  kind                       = "AIServices"
  sku_name                   = "S0"
  custom_subdomain_name      = local.ai_name # gives the resource its own endpoint URL
  project_management_enabled = true          # added: the Foundry portal turned this on
  tags                       = local.tags
  identity { # added: the Foundry portal added this
    type = "SystemAssigned"
  }
}

# 3a. Chat model deployment
resource "azurerm_cognitive_deployment" "chat" {
  name                 = "gpt-5-mini"
  cognitive_account_id = azurerm_cognitive_account.ai.id

  model {
    format  = "OpenAI"
    name    = "gpt-5-mini"
    version = var.chat_model_version
  }

  sku {
    name     = "GlobalStandard"
    capacity = 10 # thousands of tokens per minute
  }
}

# 3b. Embedding model deployment
resource "azurerm_cognitive_deployment" "embedding" {
  name                 = "text-embedding-3-small"
  cognitive_account_id = azurerm_cognitive_account.ai.id

  model {
    format  = "OpenAI"
    name    = "text-embedding-3-small"
    version = "1"
  }

  sku {
    name     = "GlobalStandard"
    capacity = 10
  }

  # Azure allows one deployment change at a time per resource, so create these one after the other
  depends_on = [azurerm_cognitive_deployment.chat]
}

# 4. AI Search, free tier (one per subscription)
resource "azurerm_search_service" "search" {
  name                = local.search_name
  resource_group_name = azurerm_resource_group.rg.name
  location            = var.search_location
  sku                 = "free"
  tags                = local.tags

  # Accept both API keys (your laptop) and Entra ID tokens (the app on AKS)
  local_authentication_enabled = true
  authentication_failure_mode  = "http401WithBearerChallenge"
}
