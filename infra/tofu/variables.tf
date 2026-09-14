variable "aws_region" {
  type    = string
  default = "eu-west-3"
}

variable "aws_account_id" {
  type = string
}

variable "cf_api_token" {
  type      = string
  sensitive = true
}

variable "cf_zone_id" {
  type = string
}

variable "domain_name" {
  type    = string
  default = "ideologicalatlas.com"
}

variable "frontend_host" {
  type    = string
  default = "ideologicalatlas.com"
}

variable "www_host" {
  type    = string
  default = "www.ideologicalatlas.com"
}

variable "api_host" {
  type    = string
  default = "backend.ideologicalatlas.com"
}

variable "media_host" {
  type    = string
  default = "media.ideologicalatlas.com"
}

variable "mail_from_domain" {
  type    = string
  default = "mail.ideologicalatlas.com"
}

variable "stack_name" {
  type    = string
  default = "ideological-atlas"
}

variable "cdk_outputs_file" {
  type    = string
  default = "../cdk/cdk-outputs.json"
}

variable "cloudflare_proxied" {
  type    = bool
  default = false
}

variable "jwt_secret" {
  type      = string
  sensitive = true
}

variable "google_client_id" {
  type    = string
  default = ""
}

variable "ses_from_email" {
  type    = string
  default = "noreply@ideologicalatlas.com"
}

variable "ses_from_name" {
  type    = string
  default = "Ideological Atlas"
}

variable "base_site_url" {
  type    = string
  default = "https://ideologicalatlas.com"
}

variable "media_base_url" {
  type    = string
  default = "https://media.ideologicalatlas.com"
}

variable "google_site_verification" {
  description = "Google site verification token published as a TXT record at the zone apex"
  type        = string
  default     = ""
}
