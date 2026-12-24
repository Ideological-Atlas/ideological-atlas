import os
from dataclasses import dataclass


@dataclass(frozen=True)
class StackConfig:
    account: str
    region: str
    edge_region: str
    stack_name: str
    domain_name: str
    frontend_host: str
    www_host: str
    api_host: str
    media_host: str
    backend_artifact: str
    frontend_open_next_path: str
    frontend_asset_path: str
    ses_from_email: str
    google_client_id: str
    jwt_secret: str
    superuser_email: str
    # Euros per month that the AWS account can cost.
    monthly_budget: float = 10
    budget_alert_email: str = ""
    api_version: str = "v1"
    hero_image_url: str = "https://media.ideologicalatlas.com/hero.jpg"
    github_url: str = "https://github.com/Ideological-Atlas"

    @staticmethod
    def from_environment() -> "StackConfig":
        project_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        open_next_path = os.environ.get(
            "FRONTEND_OPEN_NEXT_PATH", os.path.join(project_dir, "frontend", ".open-next")
        )
        account = os.environ.get("AWS_ACCOUNT_ID", os.environ.get("CDK_DEFAULT_ACCOUNT", ""))
        if account in {"", "CHANGE-ME"}:
            account = ""

        return StackConfig(
            account=account,
            region=os.environ.get("AWS_REGION", "eu-west-3"),
            edge_region="us-east-1",
            stack_name=os.environ.get("STACK_NAME", "ideological-atlas"),
            domain_name=os.environ.get("DOMAIN", "ideologicalatlas.com"),
            frontend_host=os.environ.get("FRONTEND_HOST", "ideologicalatlas.com"),
            www_host=os.environ.get("WWW_HOST", "www.ideologicalatlas.com"),
            api_host=os.environ.get("API_HOST", "backend.ideologicalatlas.com"),
            media_host=os.environ.get("MEDIA_HOST", "media.ideologicalatlas.com"),
            backend_artifact=os.environ.get(
                "BACKEND_ARTIFACT", os.path.join(project_dir, "backend", "dist", "api.zip")
            ),
            frontend_open_next_path=open_next_path,
            frontend_asset_path=os.environ.get(
                "FRONTEND_ASSET_PATH", os.path.join(open_next_path, "assets")
            ),
            ses_from_email=os.environ.get("SES_FROM_EMAIL", "noreply@ideologicalatlas.com"),
            google_client_id=os.environ.get("GOOGLE_CLIENT_ID")
            or os.environ.get("NEXT_PUBLIC_GOOGLE_CLIENT_ID", ""),
            jwt_secret=os.environ.get("JWT_SECRET", ""),
            superuser_email=os.environ.get("SUPERUSER_EMAIL", ""),
            monthly_budget=float(os.environ.get("MONTHLY_BUDGET") or 10),
            budget_alert_email=os.environ.get("BUDGET_ALERT_EMAIL")
            or os.environ.get("SUPERUSER_EMAIL", ""),
            api_version=os.environ.get("NEXT_PUBLIC_API_VERSION", "v1"),
            hero_image_url=os.environ.get(
                "NEXT_PUBLIC_HERO_IMAGE_URL",
                f"https://{os.environ.get('MEDIA_HOST', 'media.ideologicalatlas.com')}/hero.jpg",
            ),
            github_url=os.environ.get(
                "NEXT_PUBLIC_GITHUB_URL", "https://github.com/Ideological-Atlas"
            ),
        )
