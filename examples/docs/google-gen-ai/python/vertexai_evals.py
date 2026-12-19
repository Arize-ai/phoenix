"""Use Gemini on Vertex AI as the judge model, through the Google Gen AI SDK."""

import os

# docs:start vertexai
from phoenix.evals import LLM

llm = LLM(
    provider="google",
    model="gemini-2.5-flash",
    vertexai=True,
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location="us-central1",
)
# docs:end vertexai

print(llm.generate_text(prompt="Hello there, how are you?"))
