import type {
  SandboxBackendStatus,
  SandboxBackendType,
} from "./__generated__/SandboxesOverviewCardQuery.graphql";

/**
 * Lists the sandboxes that can run code now: the provider is enabled and the
 * server reports its backend as available. A hosted provider without
 * credentials is not listed.
 * @param params.providers - the sandbox providers and whether each is enabled
 * @param params.backends - the state of each provider's backend
 */
export function listAvailableSandboxes<
  Backend extends {
    readonly backendType: SandboxBackendType;
    readonly status: SandboxBackendStatus;
  },
>({
  providers,
  backends,
}: {
  providers: readonly {
    readonly backendType: SandboxBackendType;
    readonly enabled: boolean;
  }[];
  backends: readonly Backend[];
}): Backend[] {
  const enabledBackendTypes = new Set(
    providers
      .filter((provider) => provider.enabled)
      .map((provider) => provider.backendType)
  );
  return backends.filter(
    (backend) =>
      backend.status === "AVAILABLE" &&
      enabledBackendTypes.has(backend.backendType)
  );
}
