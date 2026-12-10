# Day 6: an Azure Machine Learning workspace, used as the MLflow server (experiments, runs, model registry).
# No compute is created: training runs on your laptop or the GitHub runner, so there is no hourly cost.

# 1. Storage account: where the workspace keeps run artifacts and registered model files
resource "azurerm_storage_account" "ml" {
  name                            = "stopspilot${var.suffix}" # letters and digits only, globally unique
  location                        = azurerm_resource_group.rg.location
  resource_group_name             = azurerm_resource_group.rg.name
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  tags                            = local.tags
}

# 2. Key Vault: the workspace stores its own connection secrets here (we never put anything in it)
resource "azurerm_key_vault" "ml" {
  name                       = "kv-opspilot-${var.suffix}"
  location                   = azurerm_resource_group.rg.location
  resource_group_name        = azurerm_resource_group.rg.name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  soft_delete_retention_days = 7 # shortest allowed, so a destroy + re-create is quick in a lab
  tags                       = local.tags
}

# 3. The workspace itself. It reuses Day 5's Application Insights.
resource "azurerm_machine_learning_workspace" "ml" {
  name                          = "mlw-opspilot-${var.suffix}"
  location                      = azurerm_resource_group.rg.location
  resource_group_name           = azurerm_resource_group.rg.name
  application_insights_id       = azurerm_application_insights.app.id
  key_vault_id                  = azurerm_key_vault.ml.id
  storage_account_id            = azurerm_storage_account.ml.id
  public_network_access_enabled = true
  tags                          = local.tags

  identity {
    type = "SystemAssigned"
  }
}

# 4. The pipeline may log runs and register models (you already can: you own the subscription)
resource "azurerm_role_assignment" "github_ml" {
  scope                = azurerm_machine_learning_workspace.ml.id
  role_definition_name = "AzureML Data Scientist"
  principal_id         = azurerm_user_assigned_identity.github.principal_id
}

# MLflow's address for this workspace. Not a secret: it only works for identities with a role on it.
output "mlflow_tracking_uri" {
  value = "azureml://${azurerm_machine_learning_workspace.ml.location}.api.azureml.ms/mlflow/v1.0/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${azurerm_resource_group.rg.name}/providers/Microsoft.MachineLearningServices/workspaces/${azurerm_machine_learning_workspace.ml.name}"
}

output "ml_workspace_name" {
  value = azurerm_machine_learning_workspace.ml.name
}
