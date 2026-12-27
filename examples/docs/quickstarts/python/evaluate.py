"""Evaluate Your Agent: a dataset, an LLM judge, and two experiments."""

# docs:start main
from openai import OpenAI
from phoenix.client import Client
from phoenix.evals import LLM, bind_evaluator, create_classifier

phoenix = Client()  # reads PHOENIX_ENDPOINT, default http://localhost:6006
openai = OpenAI()

dataset = phoenix.datasets.create_dataset(
    name="support-agent-policy-questions",
    examples=[
        {
            "input": {"question": "How do I return a jacket that doesn't fit?"},
            "output": {
                "expected_answer": "Start a return within 30 days of delivery; the jacket must be unworn with the tags attached. The return label costs $5.95, deducted from the refund."
            },
        },
        {
            "input": {
                "question": "I was charged twice for order #51877. Can you refund the second charge?"
            },
            "output": {
                "expected_answer": "The second charge is a temporary card authorization, not a charge. It drops off within 3 business days, so no refund is needed."
            },
        },
        {
            "input": {"question": "Do you ship to Canada, and will I pay customs fees?"},
            "output": {
                "expected_answer": "Yes. Shipping to Canada is a flat $12, and duties and taxes are collected at checkout, so nothing is due on delivery."
            },
        },
    ],
)

judge = create_classifier(
    name="correctness",
    llm=LLM(provider="openai", model="gpt-5-mini"),
    prompt_template="""Compare the provided answer to the reference answer.
Label true if it states the same policy: same time limits, fees, and conditions, in any wording.
Label false if it contradicts the reference, hedges, or leaves out a fee, limit, or condition.

Reference answer: {{reference}}
Provided answer: {{output}}""",
    choices={"true": 1.0, "false": 0.0},
)

# The expected output is {"expected_answer": ...}; hand the judge just the answer.
correctness = bind_evaluator(
    evaluator=judge, input_mapping={"reference": "reference.expected_answer"}
)


def run(system_prompt, name):
    def task(input):
        response = openai.chat.completions.create(
            model="gpt-5-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": input["question"]},
            ],
        )
        return response.choices[0].message.content

    return phoenix.experiments.run_experiment(
        dataset=dataset, task=task, evaluators=[correctness], experiment_name=name
    )


BASELINE = "You are a customer support agent for an online store. Answer the customer's question."
WITH_POLICY = f"""{BASELINE}

Store policy:
- Returns: within 30 days of delivery, unworn with tags attached. The return label costs $5.95, deducted from the refund.
- A second charge for the same order is a temporary card authorization. It drops off within 3 business days; no refund is needed.
- Shipping to Canada: a flat $12. Duties and taxes are collected at checkout, so nothing is due on delivery."""

run(BASELINE, "baseline")
run(WITH_POLICY, "with-policy")
# docs:end main
