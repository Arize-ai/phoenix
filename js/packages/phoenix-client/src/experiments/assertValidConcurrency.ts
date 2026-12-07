import invariant from "tiny-invariant";

/**
 * Throws unless `concurrency` is a positive integer.
 *
 * The experiment runners start `concurrency` workers. Zero, negative or NaN
 * values start none, so the run hangs or silently does nothing.
 */
export function assertValidConcurrency(concurrency: number): void {
  invariant(
    Number.isInteger(concurrency) && concurrency > 0,
    "concurrency must be an integer greater than 0"
  );
}
