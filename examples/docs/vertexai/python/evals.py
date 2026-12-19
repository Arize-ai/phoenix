"""Use Gemini on Vertex AI as the judge model for a Phoenix evaluator."""

import pandas as pd

# docs:start evals
from phoenix.evals import LLM, evaluate_dataframe
from phoenix.evals.metrics import FaithfulnessEvaluator

llm = LLM(provider="vertex", model="gemini-2.5-flash")
evaluator = FaithfulnessEvaluator(llm=llm)
# docs:end evals

df = pd.DataFrame(
    [
        {
            "input": "Why is the sky blue?",
            "output": "Air scatters blue light more than red light.",
            "context": "Rayleigh scattering by air molecules is strongest for short wavelengths.",
        }
    ]
)
# docs:start evaluate
results_df = evaluate_dataframe(dataframe=df, evaluators=[evaluator])
# docs:end evaluate
print(results_df.filter(like="faithfulness").to_string())
