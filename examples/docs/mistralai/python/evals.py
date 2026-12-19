"""Use a Mistral model as the judge model for Phoenix evaluators."""

# docs:start evals
from phoenix.evals import LLM

llm = LLM(provider="litellm", model="mistral/mistral-large-latest")
# docs:end evals

# docs:start generate
response = llm.generate_text(prompt="Hello there, how are you?")
print(response)
# docs:end generate
