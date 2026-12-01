terraform {
  required_version = ">= 1.6"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0" # any 4.x release; 5.x has breaking changes, upgrade on purpose later
    }
  }
}

provider "azurerm" {
  features {}
  # subscription_id is read from the ARM_SUBSCRIPTION_ID environment variable,
  # so your subscription ID is never written into a file that goes to GitHub.
}
