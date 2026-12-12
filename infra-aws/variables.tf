variable "region" {
  description = "AWS Region for everything. us-east-2 (Ohio) has Bedrock (Nova 2 Lite, Titan V2), S3 Vectors and Lambda."
  type        = string
  default     = "us-east-2"
}

variable "suffix" {
  description = "Short unique text added to global names, same idea as on Azure (e.g. sv1201)"
  type        = string
}

variable "github_repo" {
  description = "GitHub repo as it appears in the OIDC token subject (copy the value from infra/terraform.tfvars)"
  type        = string
}

variable "alert_email" {
  description = "Where the monthly budget alert is sent"
  type        = string
}

variable "monthly_budget_usd" {
  description = "Budget alarm threshold in US dollars per month"
  type        = number
  default     = 10
}

variable "deploy_function" {
  description = "false on the first apply (no image exists yet); true once an image is in ECR"
  type        = bool
  default     = false
}

variable "first_image_tag" {
  description = "Image tag the Lambda function starts with. Later deployments come from the pipeline."
  type        = string
  default     = "initial"
}

variable "bedrock_chat_model" {
  description = "Bedrock chat model or inference profile ID"
  type        = string
  default     = "us.amazon.nova-2-lite-v1:0"
}

variable "bedrock_embed_model" {
  description = "Bedrock embedding model ID"
  type        = string
  default     = "amazon.titan-embed-text-v2:0"
}
