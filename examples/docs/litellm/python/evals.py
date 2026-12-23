"""Use a model through LiteLLM as the judge model for a Phoenix evaluator."""

import pandas as pd

# docs:start evals
from phoenix.evals import LLM, evaluate_dataframe
from phoenix.evals.metrics import FaithfulnessEvaluator

llm = LLM(provider="litellm", model="gpt-4o")
evaluator = FaithfulnessEvaluator(llm=llm)
# docs:end evals

df = pd.DataFrame(
    [
        {
            "input": "What's the capital of China?",
            "output": "The capital of China is Beijing.",
            "context": "Beijing is the capital of the People's Republic of China.",
        }
    ]
)
# docs:start evaluate
results_df = evaluate_dataframe(dataframe=df, evaluators=[evaluator])
# docs:end evaluate
print(results_df.filter(like="faithfulness").to_string())
