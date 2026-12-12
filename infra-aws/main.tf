locals {
  name       = "opspilot"
  account_id = data.aws_caller_identity.current.account_id

  # Bedrock permissions. The "us." chat model is a cross-Region inference profile: a request may be
  # served from any US Region, so the role needs the profile itself plus the model in every Region.
  chat_model_id = replace(var.bedrock_chat_model, "/^(us|eu|apac|global)\\./", "")
  bedrock_resources = [
    "arn:aws:bedrock:${var.region}:${local.account_id}:inference-profile/${var.bedrock_chat_model}",
    "arn:aws:bedrock:*::foundation-model/${local.chat_model_id}",
    "arn:aws:bedrock:*::foundation-model/${var.bedrock_embed_model}",
  ]
}

# 1. Container registry (Azure: ACR). Keeps only the 5 newest images to keep storage near zero.
resource "aws_ecr_repository" "app" {
  name                 = "${local.name}-api"
  image_tag_mutability = "MUTABLE"
  force_delete         = true # lets terraform destroy remove it even with images inside

  image_scanning_configuration {
    scan_on_push = true # free basic vulnerability scan of every pushed image
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  repository = aws_ecr_repository.app.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the 5 newest images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 5 }
      action       = { type = "expire" }
    }]
  })
}

# 2. Vector store (Azure: AI Search index). A vector bucket holds indexes; our index holds the chunks.
resource "aws_s3vectors_vector_bucket" "runbooks" {
  vector_bucket_name = "${local.name}-vectors-${var.suffix}"
  force_destroy      = true
}

resource "aws_s3vectors_index" "runbooks" {
  vector_bucket_name = aws_s3vectors_vector_bucket.runbooks.vector_bucket_name
  index_name         = "runbooks"
  data_type          = "float32"
  dimension          = 1024     # Titan Text Embeddings V2 default
  distance_metric    = "cosine" # same idea as Azure: compare the direction of meaning

  metadata_configuration {
    non_filterable_metadata_keys = ["content"] # stored and returned, but too long to filter on
  }
}

# 3. Budget alarm: an email at 80% of the monthly budget, and if the forecast goes over it.
resource "aws_budgets_budget" "monthly" {
  name         = "${local.name}-monthly"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.alert_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.alert_email]
  }
}
