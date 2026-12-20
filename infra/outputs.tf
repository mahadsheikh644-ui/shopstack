output "site_url" {
  value = "http://${aws_eip.server.public_ip}"
}

# Add these four as repository variables in GitHub.
output "AWS_REGION" {
  value = var.region
}

output "AWS_ROLE_ARN" {
  value = aws_iam_role.deploy.arn
}

output "ECR_REPOSITORY" {
  value = aws_ecr_repository.api.repository_url
}

output "INSTANCE_ID" {
  value = aws_instance.server.id
}
