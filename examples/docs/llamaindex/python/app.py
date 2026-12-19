"""Trace a LlamaIndex query engine."""

# docs:start connect
import os

from openinference.instrumentation.llama_index import LlamaIndexInstrumentor
from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "llamaindex-app"),
)
LlamaIndexInstrumentor().instrument(tracer_provider=tracer_provider)
# docs:end connect

# docs:start run
from llama_index.core import Document, Settings, VectorStoreIndex
from llama_index.llms.openai import OpenAI

Settings.llm = OpenAI(model="gpt-5.6-terra")

documents = [Document(text="Phoenix provides observability for LLM applications.")]
index = VectorStoreIndex.from_documents(documents)
query_engine = index.as_query_engine()
response = query_engine.query("What does Phoenix provide?")
print(response)
# docs:end run

tracer_provider.force_flush()
