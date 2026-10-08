import os
import unittest
from typing import Any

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

from moto import mock_aws

from app.core import config as config_module
from app.db import client as db_client
from app.db.client import table
from app.db.keys import (
    axis_key,
    complexity_key,
    conditioner_key,
    content_gsi,
    ideology_axis_definition_key,
    ideology_key,
    new_uuid,
    section_key,
)
from app.services import content_cache
from app.services import email as email_service

COMPLEXITY_UUID = "c" * 32
SECTION_UUID = "5" * 32
AXIS_UUID = "a" * 32
AXIS_TWO_UUID = "b" * 32
CONDITIONER_UUID = "d" * 32
IDEOLOGY_UUID = "1" * 32


def create_table() -> None:
    import boto3

    client = boto3.client("dynamodb", region_name="eu-west-3")
    client.create_table(
        TableName=os.environ["TABLE_NAME"],
        AttributeDefinitions=[
            {"AttributeName": "pk", "AttributeType": "S"},
            {"AttributeName": "sk", "AttributeType": "S"},
            {"AttributeName": "gsi1pk", "AttributeType": "S"},
            {"AttributeName": "gsi1sk", "AttributeType": "S"},
        ],
        KeySchema=[
            {"AttributeName": "pk", "KeyType": "HASH"},
            {"AttributeName": "sk", "KeyType": "RANGE"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "GSI1",
                "KeySchema": [
                    {"AttributeName": "gsi1pk", "KeyType": "HASH"},
                    {"AttributeName": "gsi1sk", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )


def create_ses_identity() -> None:
    import boto3

    client = boto3.client("sesv2", region_name="eu-west-3")
    client.create_email_identity(EmailIdentity="ideologicalatlas.com")


def reset_caches() -> None:
    config_module.get_settings.cache_clear()
    db_client.get_dynamodb_resource.cache_clear()
    email_service.get_environment.cache_clear()
    email_service.get_locale.cache_clear()
    content_cache.invalidate_content()


def seed_content() -> None:
    now = "2026-01-01T00:00:00+00:00"
    items: list[dict[str, Any]] = [
        {
            **complexity_key(COMPLEXITY_UUID),
            **content_gsi("COMPLEXITY", f"00001#{COMPLEXITY_UUID}"),
            "uuid": COMPLEXITY_UUID,
            "name_es": "Concreto",
            "name_en": "Concrete",
            "description_es": "Nivel concreto",
            "description_en": "Concrete level",
            "complexity": 1,
            "visible": True,
            "created": now,
            "modified": now,
        },
        {
            **section_key(SECTION_UUID),
            **content_gsi("SECTION", f"economia#{SECTION_UUID}"),
            "uuid": SECTION_UUID,
            "name_es": "Economía",
            "name_en": "Economy",
            "description_es": "Sección económica",
            "description_en": "Economic section",
            "icon": None,
            "complexity_uuid": COMPLEXITY_UUID,
            "created": now,
            "modified": now,
        },
        {
            **axis_key(AXIS_UUID),
            **content_gsi("AXIS", f"libertad#{AXIS_UUID}"),
            "uuid": AXIS_UUID,
            "name_es": "Libertad",
            "name_en": "Freedom",
            "description_es": "Eje de libertad",
            "description_en": "Freedom axis",
            "left_label_es": "Control",
            "left_label_en": "Control",
            "right_label_es": "Libertad",
            "right_label_en": "Freedom",
            "section_uuid": SECTION_UUID,
            "created": now,
            "modified": now,
        },
        {
            **axis_key(AXIS_TWO_UUID),
            **content_gsi("AXIS", f"igualdad#{AXIS_TWO_UUID}"),
            "uuid": AXIS_TWO_UUID,
            "name_es": "Igualdad",
            "name_en": "Equality",
            "description_es": "Eje de igualdad",
            "description_en": "Equality axis",
            "left_label_es": "Mérito",
            "left_label_en": "Merit",
            "right_label_es": "Igualdad",
            "right_label_en": "Equality",
            "section_uuid": SECTION_UUID,
            "created": now,
            "modified": now,
        },
        {
            **conditioner_key(CONDITIONER_UUID),
            **content_gsi("CONDITIONER", f"religion#{CONDITIONER_UUID}"),
            "uuid": CONDITIONER_UUID,
            "name_es": "Religión",
            "name_en": "Religion",
            "description_es": "Condicionador",
            "description_en": "Conditioner",
            "accepted_values_es": ["catolica", "laica"],
            "accepted_values_en": ["catholic", "secular"],
            "type": "categorical",
            "source_axis_uuid": None,
            "axis_min_value": None,
            "axis_max_value": None,
            "created": now,
            "modified": now,
        },
        {
            "pk": "CONTENT#RULE",
            "sk": f"axis#{new_uuid()}",
            "gsi1pk": "CONTENT#RULE",
            "gsi1sk": f"axis#{new_uuid()}",
            "uuid": "e" * 32,
            "kind": "axis",
            "owner_uuid": AXIS_UUID,
            "conditioner_uuid": CONDITIONER_UUID,
            "name_es": "Regla",
            "name_en": "Rule",
            "description_es": None,
            "description_en": None,
            "condition_values_es": ["catolica"],
            "condition_values_en": ["catholic"],
            "created": now,
            "modified": now,
        },
        {
            **ideology_key(IDEOLOGY_UUID),
            **content_gsi("IDEOLOGY", f"liberalismo#{IDEOLOGY_UUID}"),
            "uuid": IDEOLOGY_UUID,
            "name_es": "Liberalismo",
            "name_en": "Liberalism",
            "description_supporter_es": "Defensor",
            "description_supporter_en": "Supporter",
            "description_detractor_es": "Detractor",
            "description_detractor_en": "Detractor",
            "description_neutral_es": "Neutral",
            "description_neutral_en": "Neutral",
            "color": "#ff0000",
            "flag": None,
            "background": None,
            "visible": True,
            "entity_type": "pensamiento",
            "stage_label_es": "Moderna",
            "stage_label_en": "Modern",
            "profile_status": "revisado",
            "wikipedia_urls": {"es": "https://es.wikipedia.org/wiki/Liberalismo"},
            "image_alt_es": "Liberalismo",
            "image_alt_en": "Liberalism",
            "tag_uuids": [],
            "country_ids": [1],
            "region_ids": [],
            "religion_uuids": [],
            "axis_definition_count": 20,
            "created": now,
            "modified": now,
        },
        {
            **ideology_axis_definition_key(IDEOLOGY_UUID, AXIS_UUID),
            "uuid": "f" * 32,
            "ideology_uuid": IDEOLOGY_UUID,
            "axis_uuid": AXIS_UUID,
            "value": 80,
            "margin_left": 10,
            "margin_right": 10,
            "is_indifferent": False,
            "created": now,
            "modified": now,
        },
    ]
    table().batch_put(items)
    content_cache.invalidate_content()


class BaseTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.mock = mock_aws()
        self.mock.start()
        self.addCleanup(self.mock.stop)
        create_table()
        create_ses_identity()
        reset_caches()

    def api(self) -> Any:
        from fastapi.testclient import TestClient

        from app.main import app

        return TestClient(app, raise_server_exceptions=False)

    def register_user(
        self, email: str = "user@example.com", password: str = "Sup3rSecret!"
    ) -> dict[str, Any]:
        client = self.api()
        response = client.post("/api/register/", json={"email": email, "password": password})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def create_verified_user(
        self,
        email: str = "verified@example.com",
        password: str = "Sup3rSecret!",
        is_superuser: bool = False,
    ) -> tuple[dict[str, Any], str]:
        from app.core.security import create_access_token
        from app.repositories import users as users_repo

        user = users_repo.create_user(
            email=email,
            password=password,
            is_verified=True,
            is_superuser=is_superuser,
        )
        return user, create_access_token(user["uuid"])

    def auth_headers(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}
