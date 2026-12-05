variable "suffix" {
  description = "Short unique suffix for globally unique names, e.g. your initials + date"
  type        = string
}

variable "location" {
  description = "Region for the resource group and the Foundry resource"
  type        = string
  default     = "eastus2"
}

variable "search_location" {
  description = "Region for the free AI Search service (eastus2 had no free capacity)"
  type        = string
  default     = "centralus"
}

variable "chat_model_version" {
  description = "Version of the gpt-5-mini model to deploy"
  type        = string
  default     = "2025-08-07"
}

variable "aks_node_size" {
  description = "VM size for the single AKS node (2 vCPU, 8 GB)"
  type        = string
  default     = "Standard_D2s_v5"
}
