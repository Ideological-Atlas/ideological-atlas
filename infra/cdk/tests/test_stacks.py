import json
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
    (open_next / "assets" / "BUILD_ID").write_text("test-build-id", encoding="utf-8")
    (open_next / "cache" / "test-build-id").mkdir(parents=True)
    (open_next / "cache" / "test-build-id" / "_not-found.cache").write_text(
        "cache", encoding="utf-8"
    )
    (open_next / "server-functions" / "default").mkdir(parents=True)
    (open_next / "server-functions" / "default" / "index.mjs").write_text(
        "export const handler = async () => ({ statusCode: 200 });", encoding="utf-8"
    )
    (open_next / "image-optimization-function").mkdir()
    (open_next / "image-optimization-function" / "index.mjs").write_text(
        "export const handler = async () => ({ statusCode: 200 });", encoding="utf-8"
    )
    (open_next / "revalidation-function").mkdir()
    (open_next / "revalidation-function" / "index.mjs").write_text(
        "export const handler = async () => ({ statusCode: 200 });", encoding="utf-8"
    )
    (open_next / "dynamodb-provider").mkdir()
    (open_next / "dynamodb-provider" / "index.mjs").write_text(
        "export const handler = async () => ({ statusCode: 200 });", encoding="utf-8"
    )
    (open_next / "open-next.output.json").write_text(
        json.dumps(
            {
                "origins": {
                    "s3": {"type": "s3", "originPath": "_assets"},
                    "imageOptimizer": {
                        "type": "function",
                        "handler": "index.handler",
                        "bundle": ".open-next/image-optimization-function",
                    },
                    "default": {
                        "type": "function",
                        "handler": "index.handler",
                        "bundle": ".open-next/server-functions/default",
                    },
                },
                "behaviors": [
                    {"pattern": "_next/image*", "origin": "imageOptimizer"},
                    {"pattern": "_next/data/*", "origin": "default"},
                    {"pattern": "*", "origin": "default"},
                    {"pattern": "BUILD_ID", "origin": "s3"},
                    {"pattern": "_next/*", "origin": "s3"},
                    {"pattern": "logo.png", "origin": "s3"},
                ],
                "additionalProps": {
                    "initializationFunction": {
                        "handler": "index.handler",
                        "bundle": ".open-next/dynamodb-provider",
                    },
                    "revalidationFunction": {
                        "handler": "index.handler",
                        "bundle": ".open-next/revalidation-function",
                    },
                },
            }
        ),
        encoding="utf-8",
    )

    artifact = directory / "api.zip"
    artifact.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    return open_next, artifact


class AppStackTestCase(unittest.TestCase):
    tmpdir: tempfile.TemporaryDirectory
    config: StackConfig
    stack: AppStack
    template: Template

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
            api_version="v1",
            hero_image_url="https://media.ideologicalatlas.com/hero.jpg",
            github_url="https://github.com/Ideological-Atlas",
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
                "MemorySize": 2048,
                "Timeout": 29,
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
        # One HTTP API for the backend and another one fronting the SSR function behind CloudFront.
        self.template.resource_count_is("AWS::ApiGatewayV2::Api", 2)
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

    def test_public_cache_is_bounded_and_separates_rsc(self) -> None:
        resources = self.template.find_resources("AWS::CloudFront::CachePolicy")
        policies = {
            key: value["Properties"]["CachePolicyConfig"] for key, value in resources.items()
        }
        public_id, public = next(
            (key, value) for key, value in policies.items() if value["MaxTTL"] == 60
        )
        self.assertEqual(public["MinTTL"], 0)
        variants = public["ParametersInCacheKeyAndForwardedToOrigin"]
        self.assertEqual(variants["CookiesConfig"]["CookieBehavior"], "none")
        self.assertIn("rsc", variants["HeadersConfig"]["Headers"])
        self.assertIn("next-router-state-tree", variants["HeadersConfig"]["Headers"])
        distributions = self.template.find_resources("AWS::CloudFront::Distribution")
        behaviours = [
            behaviour
            for distribution in distributions.values()
            for behaviour in distribution["Properties"]["DistributionConfig"].get(
                "CacheBehaviors", []
            )
        ]
        cached_paths = {
            entry["PathPattern"]
            for entry in behaviours
            if entry.get("CachePolicyId") == {"Ref": public_id}
        }
        self.assertEqual(
            cached_paths,
            {
                f"/{locale}{path}"
                for locale in ("es", "en")
                for path in (
                    "",
                    "/about",
                    "/features",
                    "/contribute",
                    "/legal/terms-of-use",
                    "/legal/privacy-policy",
                )
            },
        )

    def test_image_cache_separates_source_size_quality_and_format(self) -> None:
        policies = self.template.find_resources("AWS::CloudFront::CachePolicy")
        image = next(
            value["Properties"]["CachePolicyConfig"]
            for value in policies.values()
            if value["Properties"]["CachePolicyConfig"]["MaxTTL"] != 60
        )
        variants = image["ParametersInCacheKeyAndForwardedToOrigin"]
        self.assertEqual(set(variants["QueryStringsConfig"]["QueryStrings"]), {"url", "w", "q"})
        self.assertIn("Accept", variants["HeadersConfig"]["Headers"])
        self.assertEqual(image["MinTTL"], 0)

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

    def test_api_lambda_allows_the_frontend_origins(self) -> None:
        functions = self.template.find_resources("AWS::Lambda::Function")
        api_function = next(
            resource
            for resource in functions.values()
            if resource["Properties"].get("FunctionName") == "ideological-atlas-api"
        )
        variables = api_function["Properties"]["Environment"]["Variables"]

        self.assertEqual(
            variables["CORS_ALLOWED_ORIGINS"],
            "https://ideologicalatlas.com,https://www.ideologicalatlas.com",
        )

    def test_frontend_tag_cache_table_shape(self) -> None:
        self.template.has_resource_properties(
            "AWS::DynamoDB::Table",
            {
                "BillingMode": "PAY_PER_REQUEST",
                "KeySchema": [
                    {"AttributeName": "tag", "KeyType": "HASH"},
                    {"AttributeName": "path", "KeyType": "RANGE"},
                ],
                "GlobalSecondaryIndexes": [
                    Match.object_like(
                        {
                            "IndexName": "revalidate",
                            "KeySchema": [
                                {"AttributeName": "path", "KeyType": "HASH"},
                                {"AttributeName": "revalidatedAt", "KeyType": "RANGE"},
                            ],
                        }
                    )
                ],
                "TimeToLiveSpecification": {"AttributeName": "expire", "Enabled": True},
            },
        )

    def test_frontend_revalidation_queue_and_event_source(self) -> None:
        self.template.resource_count_is("AWS::SQS::Queue", 1)
        self.template.has_resource_properties("AWS::SQS::Queue", {"FifoQueue": True})
        self.template.resource_count_is("AWS::Lambda::EventSourceMapping", 1)

    def test_server_function_environment(self) -> None:
        functions = self.template.find_resources("AWS::Lambda::Function")
        server_function = next(
            resource
            for resource in functions.values()
            if "NEXT_PUBLIC_API_BASE_URL"
            in resource["Properties"].get("Environment", {}).get("Variables", {})
        )
        variables = server_function["Properties"]["Environment"]["Variables"]

        self.assertEqual(variables["CACHE_BUCKET_KEY_PREFIX"], "_cache")
        self.assertEqual(variables["CACHE_BUCKET_REGION"], "eu-west-3")
        self.assertEqual(variables["OPEN_NEXT_BUILD_ID"], "test-build-id")
        self.assertEqual(variables["REVALIDATION_QUEUE_REGION"], "eu-west-3")
        self.assertEqual(
            variables["NEXT_PUBLIC_API_BASE_URL"], "https://backend.ideologicalatlas.com"
        )
        self.assertEqual(variables["NEXT_PUBLIC_GOOGLE_CLIENT_ID"], "client-id")
        self.assertEqual(
            variables["NEXT_PUBLIC_MEDIA_BASE_URL"], "https://media.ideologicalatlas.com"
        )
        self.assertEqual(server_function["Properties"]["Architectures"], ["arm64"])

    def test_image_function_reads_the_assets_prefix(self) -> None:
        functions = self.template.find_resources("AWS::Lambda::Function")
        image_function = next(
            resource
            for resource in functions.values()
            if resource["Properties"]
            .get("Environment", {})
            .get("Variables", {})
            .get("BUCKET_KEY_PREFIX")
            == "_assets"
        )
        variables = image_function["Properties"]["Environment"]["Variables"]

        self.assertEqual(variables["NODE_ENV"], "production")
        self.assertEqual(image_function["Properties"]["Architectures"], ["arm64"])

    def test_frontend_function_urls_use_buffered_invocations(self) -> None:
        urls = self.template.find_resources("AWS::Lambda::Url")

        # Only the image optimizer is exposed through a function URL; the SSR function goes through
        # API Gateway because CloudFront cannot sign POST bodies for function URLs.
        self.assertEqual(len(urls), 1)
        for url in urls.values():
            self.assertEqual(url["Properties"]["AuthType"], "AWS_IAM")
            self.assertNotEqual(url["Properties"].get("InvokeMode"), "RESPONSE_STREAM")

    def test_frontend_function_urls_allow_cloudfront(self) -> None:
        permissions = self.template.find_resources("AWS::Lambda::Permission")
        url_permissions = [
            resource
            for resource in permissions.values()
            if resource["Properties"].get("Action") == "lambda:InvokeFunctionUrl"
        ]
        invoke_permissions = [
            resource
            for resource in permissions.values()
            if resource["Properties"].get("Action") == "lambda:InvokeFunction"
            and resource["Properties"].get("Principal") == "cloudfront.amazonaws.com"
        ]

        self.assertEqual(len(url_permissions), 1)
        self.assertEqual(len(invoke_permissions), 1)
        for permission in url_permissions:
            properties = permission["Properties"]
            self.assertEqual(properties["Principal"], "cloudfront.amazonaws.com")
            self.assertEqual(properties["FunctionUrlAuthType"], "AWS_IAM")
            self.assertIn("SourceArn", properties)
        for permission in invoke_permissions:
            properties = permission["Properties"]
            self.assertEqual(properties["Principal"], "cloudfront.amazonaws.com")
            self.assertTrue(properties["InvokedViaFunctionUrl"])
            self.assertIn("SourceArn", properties)

    def test_frontend_ssr_goes_through_api_gateway(self) -> None:
        routes = self.template.find_resources("AWS::ApiGatewayV2::Route")
        self.assertTrue(
            any(route["Properties"].get("RouteKey") == "$default" for route in routes.values())
        )
        distributions = self.template.find_resources("AWS::CloudFront::Distribution")
        frontend = next(
            resource
            for resource in distributions.values()
            if resource["Properties"]["DistributionConfig"]["Aliases"]
            == ["ideologicalatlas.com", "www.ideologicalatlas.com"]
        )
        origins = frontend["Properties"]["DistributionConfig"]["Origins"]
        self.assertTrue(
            any("execute-api" in json.dumps(origin.get("DomainName", "")) for origin in origins)
        )

    def test_frontend_distribution_serves_assets_and_images(self) -> None:
        distributions = self.template.find_resources("AWS::CloudFront::Distribution")
        frontend = next(
            resource
            for resource in distributions.values()
            if resource["Properties"]["DistributionConfig"]["Aliases"]
            == ["ideologicalatlas.com", "www.ideologicalatlas.com"]
        )
        distribution_config = frontend["Properties"]["DistributionConfig"]

        self.assertTrue(
            any(origin.get("OriginPath") == "/_assets" for origin in distribution_config["Origins"])
        )
        patterns = {behavior["PathPattern"] for behavior in distribution_config["CacheBehaviors"]}
        self.assertIn("/_next/*", patterns)
        self.assertIn("/_next/image*", patterns)

    def test_frontend_assets_and_cache_are_deployed(self) -> None:
        self.template.resource_count_is("Custom::CDKBucketDeployment", 2)

    def test_outputs_expose_frontend_and_media_domains(self) -> None:
        outputs = self.template.to_json()["Outputs"]

        self.assertIn("FrontendDistributionDomain", outputs)
        self.assertIn("MediaDomain", outputs)
        self.assertIn("ApiDomainName", outputs)


if __name__ == "__main__":
    unittest.main()
