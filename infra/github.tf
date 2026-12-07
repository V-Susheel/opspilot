# Day 4: an identity for GitHub Actions, so the pipeline signs in to Azure with OIDC (no secrets).

variable "github_repo" {
  description = "Your GitHub repository as owner/name, e.g. V-Susheel/opspilot (case matters)"
  type        = string
}

# 1. The pipeline's own identity
resource "azurerm_user_assigned_identity" "github" {
  name                = "id-opspilot-github"
  resource_group_name = azurerm_resource_group.rg.name
  location            = azurerm_resource_group.rg.location
  tags                = local.tags
}

# 2a. Trust GitHub runs on the main branch (the build-and-push job)
resource "azurerm_federated_identity_credential" "github_main" {
  name                = "github-main-branch"
  resource_group_name = azurerm_resource_group.rg.name
  parent_id           = azurerm_user_assigned_identity.github.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = "https://token.actions.githubusercontent.com"
  subject             = "repo:${var.github_repo}:ref:refs/heads/main"
}

# 2b. Trust GitHub runs in the "production" environment (the deploy job, after approval)
resource "azurerm_federated_identity_credential" "github_production" {
  name                = "github-production-env"
  resource_group_name = azurerm_resource_group.rg.name
  parent_id           = azurerm_user_assigned_identity.github.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = "https://token.actions.githubusercontent.com"
  subject             = "repo:${var.github_repo}:environment:production"

  # Azure allows one federated credential change at a time per identity
  depends_on = [azurerm_federated_identity_credential.github_main]
}

# 3. What the pipeline may do: push images, and fetch the cluster's credentials
resource "azurerm_role_assignment" "github_acr_push" {
  scope                = azurerm_container_registry.acr.id
  role_definition_name = "AcrPush"
  principal_id         = azurerm_user_assigned_identity.github.principal_id
}

resource "azurerm_role_assignment" "github_aks_user" {
  scope                = azurerm_kubernetes_cluster.aks.id
  role_definition_name = "Azure Kubernetes Service Cluster User Role"
  principal_id         = azurerm_user_assigned_identity.github.principal_id
}

output "github_client_id" {
  value = azurerm_user_assigned_identity.github.client_id
}

output "subscription_id" {
  value = data.azurerm_client_config.current.subscription_id
}
