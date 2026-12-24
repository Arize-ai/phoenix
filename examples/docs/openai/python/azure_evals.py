"""Use an Azure OpenAI deployment as the judge model for a Phoenix evaluator."""

import os

# docs:start azure
from phoenix.evals import LLM

llm = LLM(
    provider="azure",
    model="gpt-4o",  # the deployment name
    api_key=os.environ["AZURE_OPENAI_API_KEY"],
    api_version="2024-02-01",
    base_url=os.environ["AZURE_OPENAI_ENDPOINT"],
)
# docs:end azure

print(llm.generate_text(prompt="Reply with the word ready."))
