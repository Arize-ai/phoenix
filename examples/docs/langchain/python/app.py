"""Trace a LangChain chain."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "langchain-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

prompt = ChatPromptTemplate.from_template("{x} {y} {z}?").partial(x="why is", z="blue")
chain = prompt | ChatOpenAI(model="gpt-5.6-terra")
response = chain.invoke(dict(y="sky"))
print(response.content)
# docs:end run

tracer_provider.force_flush()
