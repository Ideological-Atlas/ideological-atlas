locals {
  parameter_prefix = "/${var.stack_name}/prod"

  cdk_outputs = fileexists(var.cdk_outputs_file) ? jsondecode(file(var.cdk_outputs_file)) : {}
  # `lookup` cannot default to `{}` once the outputs file exists: the empty object type does not
  # unify with the decoded objects. `try` keeps the fallback usable before the first CDK deploy.
  app_outputs = try(local.cdk_outputs["${var.stack_name}-app"], {})

  frontend_domain = lookup(local.app_outputs, "FrontendDistributionDomain", "")
  frontend_id     = lookup(local.app_outputs, "FrontendDistributionId", "")
  media_domain    = lookup(local.app_outputs, "MediaDomain", "")
  api_domain      = lookup(local.app_outputs, "ApiDomainName", "")
}

resource "aws_acm_certificate" "frontend" {
  provider    = aws.us_east_1
  domain_name = var.frontend_host
  subject_alternative_names = [
    var.www_host,
  ]
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_acm_certificate" "media" {
  provider          = aws.us_east_1
  domain_name       = var.media_host
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_acm_certificate" "api" {
  domain_name       = var.api_host
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "cloudflare_record" "frontend_validation" {
  for_each = {
    for option in aws_acm_certificate.frontend.domain_validation_options :
    option.domain_name => option
  }

  zone_id = var.cf_zone_id
  name    = trimsuffix(replace(each.value.resource_record_name, ".${var.domain_name}.", ""), ".")
  type    = each.value.resource_record_type
  content = trimsuffix(each.value.resource_record_value, ".")
  ttl     = 60
  proxied = false
}

resource "cloudflare_record" "media_validation" {
  for_each = {
    for option in aws_acm_certificate.media.domain_validation_options :
    option.domain_name => option
  }

  zone_id = var.cf_zone_id
  name    = trimsuffix(replace(each.value.resource_record_name, ".${var.domain_name}.", ""), ".")
  type    = each.value.resource_record_type
  content = trimsuffix(each.value.resource_record_value, ".")
  ttl     = 60
  proxied = false
}

resource "cloudflare_record" "api_validation" {
  for_each = {
    for option in aws_acm_certificate.api.domain_validation_options :
    option.domain_name => option
  }

  zone_id = var.cf_zone_id
  name    = trimsuffix(replace(each.value.resource_record_name, ".${var.domain_name}.", ""), ".")
  type    = each.value.resource_record_type
  content = trimsuffix(each.value.resource_record_value, ".")
  ttl     = 60
  proxied = false
}

resource "aws_acm_certificate_validation" "frontend" {
  provider                = aws.us_east_1
  certificate_arn         = aws_acm_certificate.frontend.arn
  validation_record_fqdns = [for record in cloudflare_record.frontend_validation : record.hostname]
}

resource "aws_acm_certificate_validation" "media" {
  provider                = aws.us_east_1
  certificate_arn         = aws_acm_certificate.media.arn
  validation_record_fqdns = [for record in cloudflare_record.media_validation : record.hostname]
}

resource "aws_acm_certificate_validation" "api" {
  certificate_arn         = aws_acm_certificate.api.arn
  validation_record_fqdns = [for record in cloudflare_record.api_validation : record.hostname]
}

resource "aws_ssm_parameter" "cert_frontend_arn" {
  name  = "${local.parameter_prefix}/cert-frontend-arn"
  type  = "String"
  value = aws_acm_certificate.frontend.arn
}

resource "aws_ssm_parameter" "cert_media_arn" {
  name  = "${local.parameter_prefix}/cert-media-arn"
  type  = "String"
  value = aws_acm_certificate.media.arn
}

resource "aws_ssm_parameter" "cert_api_arn" {
  name  = "${local.parameter_prefix}/cert-api-arn"
  type  = "String"
  value = aws_acm_certificate.api.arn
}

resource "aws_ssm_parameter" "jwt_secret" {
  name  = "${local.parameter_prefix}/jwt_secret"
  type  = "SecureString"
  value = var.jwt_secret
}

resource "aws_ssm_parameter" "google_client_id" {
  name  = "${local.parameter_prefix}/google_client_id"
  type  = "String"
  value = var.google_client_id
}

resource "aws_ssm_parameter" "ses_from_email" {
  name  = "${local.parameter_prefix}/ses_from_email"
  type  = "String"
  value = var.ses_from_email
}

resource "aws_ssm_parameter" "ses_from_name" {
  name  = "${local.parameter_prefix}/ses_from_name"
  type  = "String"
  value = var.ses_from_name
}

resource "aws_ssm_parameter" "base_site_url" {
  name  = "${local.parameter_prefix}/base_site_url"
  type  = "String"
  value = var.base_site_url
}

resource "aws_ssm_parameter" "media_base_url" {
  name  = "${local.parameter_prefix}/media_base_url"
  type  = "String"
  value = var.media_base_url
}

resource "aws_sesv2_email_identity" "main" {
  email_identity = var.domain_name
}

resource "aws_sesv2_email_identity_mail_from_attributes" "main" {
  email_identity         = aws_sesv2_email_identity.main.email_identity
  behavior_on_mx_failure = "USE_DEFAULT_VALUE"
  mail_from_domain       = var.mail_from_domain
}

resource "cloudflare_record" "dkim" {
  # Easy DKIM always publishes three tokens for a domain identity. Using a constant keeps the
  # resource count known before the identity exists, so the first plan and apply do not fail.
  count = 3

  zone_id = var.cf_zone_id
  name    = "${aws_sesv2_email_identity.main.dkim_signing_attributes[0].tokens[count.index]}._domainkey"
  type    = "CNAME"
  content = "${aws_sesv2_email_identity.main.dkim_signing_attributes[0].tokens[count.index]}.dkim.amazonses.com"
  ttl     = 300
  proxied = false
}

resource "cloudflare_record" "mail_from_mx" {
  zone_id  = var.cf_zone_id
  name     = trimsuffix(replace(var.mail_from_domain, ".${var.domain_name}", ""), ".")
  type     = "MX"
  content  = "feedback-smtp.${var.aws_region}.amazonses.com"
  priority = 10
  ttl      = 300
  proxied  = false
}

resource "cloudflare_record" "mail_from_spf" {
  zone_id = var.cf_zone_id
  name    = trimsuffix(replace(var.mail_from_domain, ".${var.domain_name}", ""), ".")
  type    = "TXT"
  content = "v=spf1 include:amazonses.com ~all"
  ttl     = 300
  proxied = false
}

resource "cloudflare_record" "google_site_verification" {
  count = var.google_site_verification == "" ? 0 : 1

  zone_id = var.cf_zone_id
  name    = "@"
  type    = "TXT"
  content = var.google_site_verification
  ttl     = 300
}

resource "cloudflare_record" "frontend" {
  count = local.frontend_domain == "" ? 0 : 1

  zone_id = var.cf_zone_id
  name    = "@"
  type    = "CNAME"
  content = local.frontend_domain
  ttl     = 300
  proxied = var.cloudflare_proxied
}

resource "cloudflare_record" "www" {
  count = local.frontend_domain == "" ? 0 : 1

  zone_id = var.cf_zone_id
  name    = "www"
  type    = "CNAME"
  content = local.frontend_domain
  ttl     = 300
  proxied = var.cloudflare_proxied
}

resource "cloudflare_record" "api" {
  count = local.api_domain == "" ? 0 : 1

  zone_id = var.cf_zone_id
  name    = trimsuffix(replace(var.api_host, ".${var.domain_name}", ""), ".")
  type    = "CNAME"
  content = local.api_domain
  ttl     = 300
  proxied = var.cloudflare_proxied
}

resource "cloudflare_record" "media" {
  count = local.media_domain == "" ? 0 : 1

  zone_id = var.cf_zone_id
  name    = trimsuffix(replace(var.media_host, ".${var.domain_name}", ""), ".")
  type    = "CNAME"
  content = local.media_domain
  ttl     = 300
  proxied = var.cloudflare_proxied
}
