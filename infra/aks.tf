# Day 3: container registry, Kubernetes cluster, and the app's identity.

data "azurerm_client_config" "current" {} # your tenant ID, used in outputs

# 1. Azure Container Registry: stores your Docker images
resource "azurerm_container_registry" "acr" {
  name                = local.acr_name
  resource_group_name = azurerm_resource_group.rg.name
  location            = azurerm_resource_group.rg.location
  sku                 = "Basic"
  admin_enabled       = false # no registry password: AKS pulls with its own identity
  tags                = local.tags
}

# 2. AKS cluster: one small node, free control plane
resource "azurerm_kubernetes_cluster" "aks" {
  name                = local.aks_name
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  dns_prefix          = local.aks_name
  sku_tier            = "Free"

  default_node_pool {
    name            = "system"
    vm_size         = var.aks_node_size
    node_count      = 1
    os_disk_size_gb = 64

    upgrade_settings {
      max_surge = "10%" # Azure's default; declared so Terraform stops trying to remove it
    }
  }

  identity {
    type = "SystemAssigned"
  }

  network_profile {
    network_plugin      = "azure"
    network_plugin_mode = "overlay"
  }

  # Both are needed for workload identity
  oidc_issuer_enabled       = true
  workload_identity_enabled = true

  tags = local.tags
}

# 3. Let the cluster's nodes pull images from the registry
resource "azurerm_role_assignment" "aks_acr_pull" {
  scope                            = azurerm_container_registry.acr.id
  role_definition_name             = "AcrPull"
  principal_id                     = azurerm_kubernetes_cluster.aks.kubelet_identity[0].object_id
  skip_service_principal_aad_check = true
}

# 4. The app's own identity (a user-assigned managed identity)
resource "azurerm_user_assigned_identity" "app" {
  name                = "id-opspilot-app"
  resource_group_name = azurerm_resource_group.rg.name
  location            = azurerm_resource_group.rg.location
  tags                = local.tags
}

# 5. Trust: tokens for Kubernetes service account "opspilot" in namespace "opspilot" may act as this identity
resource "azurerm_federated_identity_credential" "app" {
  name                = "aks-opspilot-sa"
  resource_group_name = azurerm_resource_group.rg.name
  parent_id           = azurerm_user_assigned_identity.app.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = azurerm_kubernetes_cluster.aks.oidc_issuer_url
  subject             = "system:serviceaccount:opspilot:opspilot"
}

# 6. What the identity may do: call the models, and query the search index (read only)
resource "azurerm_role_assignment" "app_openai" {
  scope                = azurerm_cognitive_account.ai.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}

resource "azurerm_role_assignment" "app_search" {
  scope                = azurerm_search_service.search.id
  role_definition_name = "Search Index Data Reader"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}
