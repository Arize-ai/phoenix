import { graphql } from "relay-runtime";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { runDatasetMutation } from "../runDatasetMutation";

const mockCommitMutation = vi.fn();

vi.mock("react-relay", async () => {
  const actual =
    await vi.importActual<typeof import("react-relay")>("react-relay");
  return {
    ...actual,
    commitMutation: (...args: unknown[]) => mockCommitMutation(...args),
  };
});

const DUMMY_MUTATION = graphql`
  mutation runDatasetMutationTestMutation($input: DeleteDatasetInput!) {
    deleteDataset(input: $input) {
      __typename
    }
  }
`;

describe("runDatasetMutation", () => {
  beforeEach(() => {
    mockCommitMutation.mockReset();
  });

  it("preserves escaped quotes and joins multiple Relay GraphQL errors", async () => {
    mockCommitMutation.mockImplementation(
      (_env: unknown, config: { onError?: (error: Error) => void }) => {
        config.onError?.(
          new Error(
            `Error fetching GraphQL query 'CreateDataset': ${JSON.stringify([
              { message: 'A dataset named "it\'s" already exists.' },
              { message: "Choose a different name." },
            ])}`
          )
        );
      }
    );

    const result = await runDatasetMutation({
      mutation: DUMMY_MUTATION,
      variables: { input: { datasetId: "ds-1" } },
      onSuccess: () => "ok",
    });

    expect(result).toEqual({
      ok: false,
      error:
        'A dataset named "it\'s" already exists.; Choose a different name.',
    });
  });

  it("falls back to raw error.message when the error has no JSON array", async () => {
    mockCommitMutation.mockImplementation(
      (_env: unknown, config: { onError?: (error: Error) => void }) => {
        config.onError?.(new Error("Network request failed"));
      }
    );

    const result = await runDatasetMutation({
      mutation: DUMMY_MUTATION,
      variables: { input: { datasetId: "ds-1" } },
      onSuccess: () => "ok",
    });

    expect(result).toEqual({
      ok: false,
      error: "Network request failed",
    });
  });
});
