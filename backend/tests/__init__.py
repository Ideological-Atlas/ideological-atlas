import os

# The suite always runs against moto, even inside the local compose container, where the service
# environment points AWS_ENDPOINT_URL at the DynamoDB container and defines its own secrets.
os.environ["AWS_REGION"] = "eu-west-3"
os.environ["AWS_ACCESS_KEY_ID"] = "testing"
os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
os.environ.pop("AWS_ENDPOINT_URL", None)
os.environ.pop("AWS_ENDPOINT_URL_S3", None)
os.environ["TABLE_NAME"] = "ideological_atlas_test"
os.environ["MEDIA_BUCKET"] = "media-test"
os.environ["MEDIA_BASE_URL"] = "https://media.example.com"
os.environ["JWT_SECRET"] = "testing-secret"
os.environ["GOOGLE_CLIENT_ID"] = "testing-client-id"
os.environ["BASE_SITE_URL"] = "http://localhost:3000"
os.environ["SES_USE_LOCAL_SMTP"] = "false"
os.environ["CORS_ALLOWED_ORIGINS"] = "http://localhost:3000,http://localhost:3031"

__all__: list[str] = []
