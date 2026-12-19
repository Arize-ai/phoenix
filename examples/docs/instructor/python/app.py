"""Trace an Instructor call that extracts structured data with OpenAI."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "my-llm-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import instructor
from openai import OpenAI
from pydantic import BaseModel


# Define your desired output structure
class UserInfo(BaseModel):
    name: str
    age: int


# Patch the OpenAI client
client = instructor.from_openai(OpenAI())

# Extract structured data from natural language
user_info = client.chat.completions.create(
    model="gpt-5.6-terra",
    reasoning_effort="none",
    response_model=UserInfo,
    messages=[{"role": "user", "content": "John Doe is 30 years old."}],
)

print(user_info.name)
# > John Doe
print(user_info.age)
# > 30
# docs:end run

tracer_provider.force_flush()
