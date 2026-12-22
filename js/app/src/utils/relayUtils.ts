import isEqualWith from "lodash/isEqualWith";
import { FRAGMENT_OWNER_KEY } from "relay-runtime";

/**
 * Compares two values read from Relay by content, ignoring which request owns
 * their fragment references.
 *
 * A refetch with new variables, such as a live time range sliding forward,
 * reads every record into a new object and gives every fragment reference a
 * new owner, even when no record changed. Comparing by content lets a caller
 * tell an unchanged record from a changed one across such a refetch.
 */
export function isRelayDataEqual(a: unknown, b: unknown): boolean {
  return isEqualWith(a, b, (_aValue, _bValue, key) =>
    key === FRAGMENT_OWNER_KEY ? true : undefined
  );
}
