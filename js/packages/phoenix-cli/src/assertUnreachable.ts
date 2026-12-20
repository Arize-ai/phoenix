/**
 * Fails type checking when a switch over a union is not exhaustive.
 */
export function assertUnreachable(_: never): never {
  throw new Error("Unreachable");
}
