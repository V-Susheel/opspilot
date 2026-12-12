# GitHub Actions signs in to AWS with OIDC, exactly like Day 4 on Azure: no stored keys.

# 1. Tell AWS to trust tokens issued by GitHub Actions (one per AWS account)
resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

# 2. The role the pipeline becomes. The trust policy is the AWS version of Azure's federated credential.
resource "aws_iam_role" "github" {
  name = "${local.name}-github"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = { "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com" }
        # Only your repo, on main or in the production environment. Nobody else's workflow.
        StringLike = { "token.actions.githubusercontent.com:sub" = [
          "repo:${var.github_repo}:ref:refs/heads/main",
          "repo:${var.github_repo}:environment:production",
        ] }
      }
    }]
  })
}

locals {
  function_arn = "arn:aws:lambda:${var.region}:${local.account_id}:function:${local.name}-api"
}

# 3. What the pipeline may do: push images, update the function, call it, and run the quality check.
resource "aws_iam_role_policy" "github" {
  name = "deploy-opspilot"
  role = aws_iam_role.github.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["ecr:GetAuthorizationToken"], Resource = "*" },
      { Effect = "Allow", Resource = aws_ecr_repository.app.arn, Action = [
        "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer",
      ] },
      { Effect = "Allow", Resource = local.function_arn, Action = [
        "lambda:UpdateFunctionCode", "lambda:GetFunction", "lambda:GetFunctionConfiguration",
        "lambda:GetFunctionUrlConfig", "lambda:InvokeFunctionUrl", "lambda:InvokeFunction",
      ] },
      { Effect = "Allow", Action = ["bedrock:InvokeModel"], Resource = local.bedrock_resources },
      { Effect = "Allow", Action = ["s3vectors:QueryVectors", "s3vectors:GetVectors"],
      Resource = aws_s3vectors_index.runbooks.index_arn },
    ]
  })
}
