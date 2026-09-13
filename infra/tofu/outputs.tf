output "frontend_certificate_arn" {
  value       = aws_acm_certificate.frontend.arn
  description = "ACM certificate ARN for the frontend CloudFront distribution"
}

output "media_certificate_arn" {
  value       = aws_acm_certificate.media.arn
  description = "ACM certificate ARN for the media CloudFront distribution"
}

output "api_certificate_arn" {
  value       = aws_acm_certificate.api.arn
  description = "ACM certificate ARN for API Gateway"
}

output "frontend_target" {
  value       = local.frontend_domain
  description = "CloudFront domain the frontend record points to"
}

output "api_target" {
  value       = local.api_domain
  description = "Regional API Gateway domain"
}

output "media_target" {
  value       = local.media_domain
  description = "CloudFront domain of the media bucket"
}
