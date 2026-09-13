import os

from aws_cdk import Duration, RemovalPolicy
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as s3deploy
from constructs import Construct


class NextJsSite(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        open_next_path: str,
        certificate_arn: str,
        domain_names: list[str],
        environment: dict[str, str],
        removal_policy: RemovalPolicy = RemovalPolicy.RETAIN,
    ) -> None:
        super().__init__(scope, construct_id)

        self.open_next_path = open_next_path
        assets_path = os.path.join(open_next_path, "assets")
        server_path = os.path.join(open_next_path, "server-function")
        image_path = os.path.join(open_next_path, "image-optimization-function")

        if not os.path.isdir(server_path):
            raise ValueError(
                f"OpenNext build not found at {server_path}. "
                "Build the frontend before synthesizing."
            )

        self.assets_bucket = s3.Bucket(
            self,
            "AssetsBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=removal_policy,
            auto_delete_objects=False,
        )

        deployment = (
            s3deploy.BucketDeployment(
                self,
                "AssetsDeployment",
                sources=[s3deploy.Source.asset(assets_path)],
                destination_bucket=self.assets_bucket,
                prune=True,
            )
            if os.path.isdir(assets_path)
            else None
        )

        self.server_function = lambda_.Function(
            self,
            "ServerFunction",
            runtime=lambda_.Runtime.NODEJS_22_X,
            architecture=lambda_.Architecture.ARM_64,
            handler="index.handler",
            code=lambda_.Code.from_asset(server_path),
            memory_size=1536,
            timeout=Duration.seconds(30),
            environment={
                "NODE_ENV": "production",
                "NEXT_TELEMETRY_DISABLED": "1",
                **environment,
            },
            log_retention=logs.RetentionDays.TWO_WEEKS,
        )

        server_url = self.server_function.add_function_url(
            auth_type=lambda_.FunctionUrlAuthType.AWS_IAM,
            invoke_mode=lambda_.InvokeMode.RESPONSE_STREAM,
        )

        server_oac = cloudfront.FunctionUrlOriginAccessControl(
            self, "ServerOac", signing=cloudfront.Signing.SIGV4_ALWAYS
        )

        server_origin = origins.FunctionUrlOrigin(
            server_url,
            origin_access_control_id=server_oac.origin_access_control_id,
            read_timeout=Duration.seconds(30),
        )

        assets_oac = cloudfront.S3OriginAccessControl(
            self, "AssetsOac", signing=cloudfront.Signing.SIGV4_ALWAYS
        )
        assets_origin = origins.S3BucketOrigin.with_origin_access_control(
            self.assets_bucket,
            origin_access_control=assets_oac,
        )

        image_function = None
        if os.path.isdir(image_path):
            image_function = lambda_.Function(
                self,
                "ImageFunction",
                runtime=lambda_.Runtime.NODEJS_22_X,
                architecture=lambda_.Architecture.ARM_64,
                handler="index.handler",
                code=lambda_.Code.from_asset(image_path),
                memory_size=1536,
                timeout=Duration.seconds(30),
                environment={"NODE_ENV": "production"},
                log_retention=logs.RetentionDays.TWO_WEEKS,
            )
            image_url = image_function.add_function_url(
                auth_type=lambda_.FunctionUrlAuthType.AWS_IAM
            )
            image_oac = cloudfront.FunctionUrlOriginAccessControl(
                self, "ImageOac", signing=cloudfront.Signing.SIGV4_ALWAYS
            )
            image_origin = origins.FunctionUrlOrigin(
                image_url, origin_access_control_id=image_oac.origin_access_control_id
            )
        else:
            image_origin = None

        additional_behaviors: dict[str, cloudfront.BehaviorOptions] = {
            "/_next/static/*": cloudfront.BehaviorOptions(
                origin=assets_origin,
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                compress=True,
            ),
            "/static/*": cloudfront.BehaviorOptions(
                origin=assets_origin,
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                compress=True,
            ),
        }

        if image_origin is not None:
            additional_behaviors["/_next/image*"] = cloudfront.BehaviorOptions(
                origin=image_origin,
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
            )

        self.distribution = cloudfront.Distribution(
            self,
            "Distribution",
            default_behavior=cloudfront.BehaviorOptions(
                origin=server_origin,
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
                origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
                allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
                compress=True,
            ),
            additional_behaviors=additional_behaviors,
            domain_names=domain_names,
            certificate=acm.Certificate.from_certificate_arn(self, "Certificate", certificate_arn),
            minimum_protocol_version=cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
            enable_logging=False,
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
        )

        if deployment is not None:
            self.distribution.node.add_dependency(deployment)
