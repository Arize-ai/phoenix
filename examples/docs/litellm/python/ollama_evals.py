"""Use a local Ollama model through LiteLLM as the judge model.

LiteLLM reads the Ollama server's URL from OLLAMA_API_BASE.
"""

# docs:start ollama
from phoenix.evals import LLM

llm = LLM(provider="litellm", model="ollama/llama3")
# docs:end ollama

print(llm.generate_text(prompt="Reply with the word ready."))
