# /// script
# requires-python = ">=3.10"
# dependencies = ["datasets", "pandas"]
# ///
"""Sample the ChatRAG-Bench conversations behind the "ChatRAG-Bench" dataset fixtures.

Writes one ``<subset>_samples.csv.gz`` per subset to the current directory. The
fixtures in ``src/phoenix/trace/fixtures.py`` load these files once they are hosted.

    uv run --script scripts/fixtures/chatrag_bench_samples.py
"""

from typing import NamedTuple

import pandas as pd
from datasets import load_dataset

RANDOM_STATE = 42


class Subset(NamedTuple):
    repository: str
    name: str
    split: str
    num_samples: int
    requires_long_contexts: bool = False


SUBSETS = (
    Subset("nvidia/ChatRAG-Bench", "hybridial", "test", 10, requires_long_contexts=True),
    Subset("nvidia/ChatRAG-Bench", "sqa", "test", 100),
    Subset("nvidia/ChatRAG-Bench", "doqa_cooking", "test", 100),
    Subset("nvidia/ChatRAG-Bench", "doqa_travel", "test", 100),
    Subset("nvidia/ChatRAG-Bench", "doqa_movies", "test", 100),
    Subset("nvidia/ChatQA-Training-Data", "synthetic_convqa", "train", 100),
)


def sample_long_conversations(*, subset: Subset) -> pd.DataFrame:
    """Sample conversations at least half as long as the subset's longest one."""
    conversations = load_dataset(subset.repository, subset.name)[subset.split].to_pandas()
    assert isinstance(conversations, pd.DataFrame)
    num_messages = conversations.messages.apply(len)
    is_long = num_messages >= num_messages.max() // 2
    if subset.requires_long_contexts:
        num_contexts = conversations.ctxs.apply(len)
        is_long &= num_contexts >= num_contexts.max() // 2
    return conversations.loc[is_long].sample(subset.num_samples, random_state=RANDOM_STATE)


def main() -> None:
    for subset in SUBSETS:
        samples = sample_long_conversations(subset=subset)
        output_path = f"{subset.name}_samples.csv.gz"
        samples.to_csv(output_path, index=False)
        print(f"Wrote {len(samples)} conversations to {output_path}")


if __name__ == "__main__":
    main()
