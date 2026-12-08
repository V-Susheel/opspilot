# Day 5: where telemetry goes (Log Analytics + Application Insights), and who may use what.

# 1. Log Analytics workspace: the database that stores the telemetry (you query it with KQL)
resource "azurerm_log_analytics_workspace" "logs" {
  name                = "log-opspilot-${var.suffix}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  tags                = local.tags
}

# 2. Application Insights: the app-monitoring view on top of that workspace
resource "azurerm_application_insights" "app" {
  name                = "appi-opspilot-${var.suffix}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  workspace_id        = azurerm_log_analytics_workspace.logs.id
  application_type    = "web"

  # Accept telemetry only from signed-in identities, never from the key inside the connection string
  local_authentication_disabled = true
  tags                          = local.tags
}

# 3. The app's identity may send telemetry
resource "azurerm_role_assignment" "app_telemetry" {
  scope                = azurerm_application_insights.app.id
  role_definition_name = "Monitoring Metrics Publisher"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}

# 4. The pipeline's identity may run the answer-quality check (call the models, query the index)
resource "azurerm_role_assignment" "github_openai" {
  scope                = azurerm_cognitive_account.ai.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = azurerm_user_assigned_identity.github.principal_id
}

resource "azurerm_role_assignment" "github_search" {
  scope                = azurerm_search_service.search.id
  role_definition_name = "Search Index Data Reader"
  principal_id         = azurerm_user_assigned_identity.github.principal_id
}

# Not a secret here: with local authentication disabled, the key inside it cannot send data on its own.
output "appinsights_connection_string" {
  value     = azurerm_application_insights.app.connection_string
  sensitive = true # Terraform marks it sensitive by default; read it with: terraform output -raw
}
