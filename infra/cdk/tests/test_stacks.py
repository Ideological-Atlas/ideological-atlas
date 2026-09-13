import tempfile
import unittest
from pathlib import Path

import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

from config import StackConfig
from stacks.app_stack import AppStack


def build_assets(directory: Path) -> tuple[Path, Path]:
    open_next = directory / ".open-next"
    (open_next / "assets" / "_next" / "static").mkdir(parents=True)
    (open_next / "assets" / "index.html").write_text("placeholder", encoding="utf-8")
    (open_next / "server-function").mkdir()
    (open_next / "server-function" / "index.mjs").write_text(
        "export const handler = async () => ({ statusCode: 200 });", encoding="utf-8"
    )
    (open_next / "image-optimization-function").mkdir()
    (open_next / "image-optimization-function" / "index.mjs").write_text(
        "export const handler = async () => ({ statusCode: 200 });", encoding="utf-8"
    )

    artifact = directory / "api.zip"
    artifact.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    return open_next, artifact


class AppStackTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmpdir = tempfile.TemporaryDirectory()
        directory = Path(cls.tmpdir.name)
        open_next, artifact = build_assets(directory)

        cls.config = StackConfig(
            account="123456789012",
            region="eu-west-3",
            edge_region="us-east-1",
            stack_name="ideological-atlas",
            domain_name="ideologicalatlas.com",
            frontend_host="ideologicalatlas.com",
            www_host="www.ideologicalatlas.com",
            api_host="backend.ideologicalatlas.com",
            media_host="media.ideologicalatlas.com",
            backend_artifact=str(artifact),
            frontend_open_next_path=str(open_next),
            frontend_asset_path=str(open_next / "assets"),
            ses_from_email="noreply@ideologicalatlas.com",
            google_client_id="client-id",
            jwt_secret="secret",
            superuser_email="admin@ideologicalatlas.com",
        )

        app = cdk.App()
        cls.stack = AppStack(
            app,
            "ideological-atlas-app",
            config=cls.config,
            env=cdk.Environment(account=cls.config.account, region=cls.config.region),
        )
        cls.template = Template.from_stack(cls.stack)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmpdir.cleanup()

    def test_dynamodb_table_shape(self) -> None:
        self.template.has_resource_properties(
            "AWS::DynamoDB::Table",
            {
                "TableName": "ideological_atlas",
                "BillingMode": "PAY_PER_REQUEST",
                "KeySchema": [
                    {"AttributeName": "pk", "KeyType": "HASH"},
                    {"AttributeName": "sk", "KeyType": "RANGE"},
                ],
                "GlobalSecondaryIndexes": [
                    Match.object_like(
                        {
                            "IndexName": "GSI1",
                            "KeySchema": [
                                {"AttributeName": "gsi1pk", "KeyType": "HASH"},
                                {"AttributeName": "gsi1sk", "KeyType": "RANGE"},
                            ],
                        }
                    )
                ],
                "TimeToLiveSpecification": {"AttributeName": "ttl", "Enabled": True},
                "PointInTimeRecoverySpecification": {"PointInTimeRecoveryEnabled": True},
            },
        )

    def test_lambda_functions_use_arm64_and_expected_handlers(self) -> None:
        self.template.has_resource_properties(
            "AWS::Lambda::Function",
            {
                "FunctionName": "ideological-atlas-api",
                "Handler": "app.main.handler",
                "Architectures": ["arm64"],
                "MemorySize": 1024,
            },
        )
        self.template.has_resource_properties(
            "AWS::Lambda::Function",
            {
                "FunctionName": "ideological-atlas-worker",
                "Handler": "app.worker.handler.handler",
                "Architectures": ["arm64"],
                "Timeout": 300,
            },
        )

    def test_api_gateway_domain_and_throttling(self) -> None:
        self.template.resource_count_is("AWS::ApiGatewayV2::Api", 1)
        self.template.resource_count_is("AWS::ApiGatewayV2::DomainName", 1)
        self.template.has_resource_properties(
            "AWS::ApiGatewayV2::DomainName",
            {"DomainName": "backend.ideologicalatlas.com"},
        )
        self.template.has_resource_properties(
            "AWS::ApiGatewayV2::Stage",
            Match.object_like(
                {
                    "StageName": "$default",
                    "DefaultRouteSettings": {
                        "ThrottlingRateLimit": 50,
                        "ThrottlingBurstLimit": 100,
                    },
                }
            ),
        )

    def test_scheduler_rules_created(self) -> None:
        self.template.resource_count_is("AWS::Scheduler::Schedule", 2)

    def test_cloudfront_distributions_created(self) -> None:
        self.template.resource_count_is("AWS::CloudFront::Distribution", 2)

    def test_ses_configuration_set_and_sns_topic(self) -> None:
        self.template.resource_count_is("AWS::SES::ConfigurationSet", 1)
        self.template.resource_count_is("AWS::SNS::Topic", 1)

    def test_media_bucket_blocks_public_access(self) -> None:
        self.template.has_resource_properties(
            "AWS::S3::Bucket",
            Match.object_like(
                {
                    "PublicAccessBlockConfiguration": {
                        "BlockPublicAcls": True,
                        "BlockPublicPolicy": True,
                        "IgnorePublicAcls": True,
                        "RestrictPublicBuckets": True,
                    }
                }
            ),
        )

    def test_lambdas_receive_table_name_and_prefix(self) -> None:
        functions = self.template.find_resources("AWS::Lambda::Function")
        api_function = next(
            resource
            for resource in functions.values()
            if resource["Properties"].get("FunctionName") == "ideological-atlas-api"
        )
        variables = api_function["Properties"]["Environment"]["Variables"]

        self.assertEqual(variables["ENVIRONMENT"], "prod")
        self.assertEqual(variables["SSM_PARAMETER_PREFIX"], "/ideological-atlas/prod")
        self.assertEqual(variables["SSM_LOAD_ON_STARTUP"], "true")
        self.assertNotIn("AWS_REGION", variables)

    def test_outputs_expose_frontend_and_media_domains(self) -> None:
        outputs = self.template.to_json()["Outputs"]

        self.assertIn("FrontendDistributionDomain", outputs)
        self.assertIn("MediaDomain", outputs)
        self.assertIn("ApiDomainName", outputs)


if __name__ == "__main__":
    unittest.main()
