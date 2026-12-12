# The running app (Azure: AKS + Helm). Created only when deploy_function = true, because Lambda
# needs an image to exist in ECR first.

# 1. The role the function runs as (Azure: the workload identity). Who may use it: the Lambda service.
resource "aws_iam_role" "app" {
  name = "${local.name}-app"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

# Write logs to CloudWatch (Azure: container logs in Log Analytics)
resource "aws_iam_role_policy_attachment" "app_logs" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# What the app may do: call the two Bedrock models and read the vector index. Nothing else.
resource "aws_iam_role_policy" "app" {
  name = "bedrock-and-vectors"
  role = aws_iam_role.app.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["bedrock:InvokeModel"], Resource = local.bedrock_resources },
      { Effect = "Allow", Action = ["s3vectors:QueryVectors", "s3vectors:GetVectors"],
      Resource = aws_s3vectors_index.runbooks.index_arn },
    ]
  })
}

# 2. Logs kept for 7 days only (they are tiny, but this keeps the account tidy)
resource "aws_cloudwatch_log_group" "app" {
  name              = "/aws/lambda/${local.name}-api"
  retention_in_days = 7
}

# 3. The function: our Docker image, run on demand. You pay per request, not per hour.
resource "aws_lambda_function" "app" {
  count = var.deploy_function ? 1 : 0

  function_name = "${local.name}-api"
  role          = aws_iam_role.app.arn
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.app.repository_url}:${var.first_image_tag}"
  architectures = ["x86_64"]
  memory_size   = 1024 # MB; Lambda gives CPU in proportion to memory
  timeout       = 60   # seconds; an answer takes a few seconds, the first (cold) call a little longer

  environment {
    variables = {
      OPSPILOT_CLOUD      = "aws"
      VECTOR_BUCKET       = aws_s3vectors_vector_bucket.runbooks.vector_bucket_name
      VECTOR_INDEX        = aws_s3vectors_index.runbooks.index_name
      BEDROCK_CHAT_MODEL  = var.bedrock_chat_model
      BEDROCK_EMBED_MODEL = var.bedrock_embed_model
    }
  }

  depends_on = [aws_cloudwatch_log_group.app, aws_iam_role_policy_attachment.app_logs]

  lifecycle {
    ignore_changes = [image_uri] # the pipeline deploys new images; Terraform must not roll them back
  }
}

# 4. An HTTPS address for the function (Azure: the Kubernetes service + port-forward).
#    AWS_IAM = every request must be signed by an AWS identity allowed to call it. Not public.
resource "aws_lambda_function_url" "app" {
  count              = var.deploy_function ? 1 : 0
  function_name      = aws_lambda_function.app[0].function_name
  authorization_type = "AWS_IAM"
}
