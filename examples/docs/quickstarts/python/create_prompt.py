"""Create a prompt with prompt metadata and prompt version metadata."""

# docs:start create
from phoenix.client import Client
from phoenix.client.types import PromptVersion

content = """\
You're an expert educator in {{ topic }}. Summarize the following article
in a few concise bullet points that are easy for beginners to understand.

{{ article }}
"""

prompt_name = "article-bullet-summarizer"
prompt = Client().prompts.create(
    name=prompt_name,
    prompt_metadata={"team": "docs", "use_case": "article-summary"},
    version=PromptVersion(
        [{"role": "user", "content": content}],
        model_name="gpt-4o-mini",
        metadata={"agent": "support", "dependencies": ["retriever"]},
    ),
)
# docs:end create
