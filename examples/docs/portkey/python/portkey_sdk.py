"""Trace calls made with the Portkey SDK."""

import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "portkey-app"),
    auto_instrument=True,
)

# docs:start portkey-sdk
from portkey_ai import Portkey

# Reads PORTKEY_API_KEY from the environment.
portkey = Portkey(virtual_key=os.environ["PORTKEY_VIRTUAL_KEY"])

response = portkey.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Explain machine learning"}],
)

# The SDK types the result as a completion or a stream; print shows either.
print(response)
# docs:end portkey-sdk

tracer_provider.force_flush()
