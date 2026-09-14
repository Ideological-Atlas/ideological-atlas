# OpenTofu

Manages everything that lives in Cloudflare plus the ACM certificates:

- CloudFront certificates (us-east-1) and API Gateway certificate (eu-west-3) with their validation
  records.
- SES domain identity, DKIM and MAIL FROM records.
- The optional Google site verification TXT record (`GOOGLE_SITE_VERIFICATION`).
- DNS records for the frontend, API and media hosts pointing at the CDK outputs.

The Google OAuth client itself is created in Google Auth Platform: the Google provider has no
resource for Google Sign-In clients, so OpenTofu only publishes the client ID to AWS through SSM.

## Deployment order

1. `tofu apply -target=aws_acm_certificate.frontend -target=aws_acm_certificate.media -target=aws_acm_certificate.api`
   to issue the certificates and validate the domain.
2. `cdk deploy --outputs-file cdk-outputs.json` inside `infra/cdk` to create the AWS infrastructure.
3. `tofu apply` to publish the final DNS records.

The root `make deploy` chains the three steps.

## Requirements

The Cloudflare token needs `Zone:DNS:Edit` and `Zone:Zone:Read` permissions on the domain zone.
After the first `tofu apply`, request SES production access in the AWS console to be able to send
email to unverified recipients.
