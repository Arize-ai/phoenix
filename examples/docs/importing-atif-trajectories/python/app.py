"""Upload an ATIF v2 file to Phoenix as one trace per agent run."""

# docs:start upload-v2
from phoenix.client import Client
from phoenix.client.helpers.atif import (
    read_atif_v2_trajectories,
    upload_atif_trajectories_as_spans,
)

trajectories = read_atif_v2_trajectories("trajectory.atif.jsonl")

client = Client()
result = upload_atif_trajectories_as_spans(client, trajectories, project_name="my-agent-eval")
print(result)  # Counts of spans received and queued
# docs:end upload-v2
