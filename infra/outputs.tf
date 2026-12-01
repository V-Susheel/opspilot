output "resource_group" {
  value = azurerm_resource_group.rg.name
}

output "openai_endpoint" {
  value = "https://${azurerm_cognitive_account.ai.custom_subdomain_name}.openai.azure.com/"
}

output "chat_deployment" {
  value = azurerm_cognitive_deployment.chat.name
}

output "embedding_deployment" {
  value = azurerm_cognitive_deployment.embedding.name
}

output "search_endpoint" {
  value = "https://${azurerm_search_service.search.name}.search.windows.net"
}

# Sensitive outputs are hidden in plan/apply output; read them with: terraform output -raw <name>
output "openai_key" {
  value     = azurerm_cognitive_account.ai.primary_access_key
  sensitive = true
}

output "search_admin_key" {
  value     = azurerm_search_service.search.primary_key
  sensitive = true
}
