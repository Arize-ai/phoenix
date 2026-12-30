"""Use a model on Amazon Bedrock as the judge model for a Phoenix evaluator."""

import pandas as pd

# docs:start evals
from phoenix.evals import LLM, evaluate_dataframe
from phoenix.evals.metrics import FaithfulnessEvaluator

llm = LLM(provider="litellm", model="bedrock/us.anthropic.claude-sonnet-4-6")
evaluator = FaithfulnessEvaluator(llm=llm)
# docs:end evals

df = pd.DataFrame(
    [
        {
            "input": "Why is the ocean salty?",
            "output": "Rivers carry dissolved minerals from rocks into the sea.",
            "context": "Rain weathers rocks; rivers carry the dissolved salts to the ocean.",
        }
    ]
)
# docs:start evaluate
results_df = evaluate_dataframe(dataframe=df, evaluators=[evaluator])
# docs:end evaluate
print(results_df.filter(like="faithfulness").to_string())
