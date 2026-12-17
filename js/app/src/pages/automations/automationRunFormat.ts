import { formatDistanceToNowStrict } from "date-fns";

const HEADLINE_PATTERN = /^#{1,6}\s+(.+)$/m;

/**
 * The one line that stands for a run's report: its first markdown heading,
 * or its first non-empty line when the report has no heading.
 */
export function getRunHeadline(summary: string | null | undefined) {
  if (!summary) {
    return null;
  }
  const heading = HEADLINE_PATTERN.exec(summary)?.[1];
  const firstLine = summary.split("\n").find((line) => line.trim().length > 0);
  return (
    (heading ?? firstLine ?? "")
      .replace(/[*`]/g, "")
      // Emphasis underscores sit at the edge of a word; ones inside a name stay.
      .replace(/(^|\s)_+|_+(?=\s|$)/g, "$1")
      .trim() || null
  );
}

/** "5 minutes ago" for a past instant, "in 3 hours" for a future one. */
export function formatRelativeTime(isoTimestamp: string) {
  return formatDistanceToNowStrict(new Date(isoTimestamp), { addSuffix: true });
}

/**
 * How long a run took, such as "42s" or "3m 05s". A run that has not
 * finished is measured up to `now`.
 * @param params - run timing
 * @param params.startedAt - ISO timestamp the run started at
 * @param params.finishedAt - ISO timestamp the run finished at, if it has
 * @param params.now - reference time in epoch milliseconds; defaults to now
 */
export function formatRunDuration({
  startedAt,
  finishedAt,
  now = Date.now(),
}: {
  startedAt: string;
  finishedAt?: string | null;
  now?: number;
}) {
  const endMs = finishedAt ? new Date(finishedAt).getTime() : now;
  const totalSeconds = Math.max(
    0,
    Math.round((endMs - new Date(startedAt).getTime()) / 1000)
  );
  if (totalSeconds < 60) {
    return `${totalSeconds}s`;
  }
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = String(totalSeconds % 60).padStart(2, "0");
  return `${minutes}m ${seconds}s`;
}
