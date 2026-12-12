# Day 7: the AWS side of OpsPilot. A separate Terraform folder with its own state, so Azure and AWS
# can be planned, applied and destroyed independently.
terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.28" # 6.28 or newer 6.x: includes the S3 Vectors resources
    }
  }
}

provider "aws" {
  region = var.region

  # Every resource gets these tags, so Cost Explorer can show "what does OpsPilot cost?"
  default_tags {
    tags = {
      project = "opspilot"
      env     = "dev"
    }
  }
}

data "aws_caller_identity" "current" {}
