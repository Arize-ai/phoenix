"""Observe Your Agent: trace a customer support agent's answers in Phoenix."""

# docs:start register
from phoenix.otel import register

register(
    project_name="support-agent",
    endpoint="http://localhost:6006/v1/traces",
    # api_key="<your-api-key>",  # only if Phoenix has authentication on
    protocol="http/protobuf",
    auto_instrument=True,
)
# docs:end register

# docs:start call
from openai import OpenAI

client = OpenAI()

questions = [
    "Where is my order #48213? The tracking page hasn't updated in four days.",
    "I was charged twice for order #51877. Can you refund the second charge?",
    "How do I return a jacket that doesn't fit?",
    "Can I change the delivery address on an order I placed this morning?",
    "My discount code SPRING20 says it has expired, but your email said it is valid until Sunday.",
    "How long does a refund take to reach my credit card?",
    "Do you ship to Canada, and will I pay customs fees?",
    "I cancelled my order an hour after placing it. Why was my card still charged?",
]

for question in questions:
    client.chat.completions.create(
        model="gpt-5-mini",
        messages=[
            {
                "role": "system",
                "content": "You are a customer support agent for an online store. Answer the customer's question.",
            },
            {"role": "user", "content": question},
        ],
    )
# docs:end call
