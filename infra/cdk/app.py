#!/usr/bin/env python
import aws_cdk as cdk

from config import StackConfig
from stacks.app_stack import AppStack

config = StackConfig.from_environment()

app = cdk.App()

AppStack(
    app,
    f"{config.stack_name}-app",
    config=config,
    env=cdk.Environment(account=config.account or None, region=config.region),
    description="API, datos, medios y frontend de Ideological Atlas",
)

app.synth()
