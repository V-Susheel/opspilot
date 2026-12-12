output "region" {
  value = var.region
}

output "ecr_repository_url" {
  value = aws_ecr_repository.app.repository_url
}

output "vector_bucket" {
  value = aws_s3vectors_vector_bucket.runbooks.vector_bucket_name
}

output "vector_index" {
  value = aws_s3vectors_index.runbooks.index_name
}

output "github_role_arn" {
  value = aws_iam_role.github.arn
}

output "function_name" {
  value = "${local.name}-api"
}

output "function_url" {
  value = var.deploy_function ? aws_lambda_function_url.app[0].function_url : "not deployed yet (deploy_function = false)"
}
