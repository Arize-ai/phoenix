"""Assume an IAM role, then use Amazon Bedrock as the judge model for Phoenix evals."""

# docs:start assume-role
import os

import boto3
from phoenix.evals import LLM

sts_client = boto3.client("sts")
response = sts_client.assume_role(
    RoleArn=os.environ["AWS_ROLE_ARN"],
    RoleSessionName="PhoenixEvalsSession",
)

creds = response["Credentials"]
os.environ["AWS_ACCESS_KEY_ID"] = creds["AccessKeyId"]
os.environ["AWS_SECRET_ACCESS_KEY"] = creds["SecretAccessKey"]
os.environ["AWS_SESSION_TOKEN"] = creds["SessionToken"]

llm = LLM(provider="litellm", model="bedrock/us.anthropic.claude-sonnet-4-6")
# docs:end assume-role

print(llm.generate_text(prompt="Reply with the word ready."))
