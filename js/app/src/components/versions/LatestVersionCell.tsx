import { CopyToClipboardButton, Link } from "@phoenix/components";
import { CellWithControlsWrap } from "@phoenix/components/table";

/**
 * A list's latest version: its number, linking to the version, and a button
 * that copies the version's ID.
 */
export function LatestVersionCell({
  versionId,
  sequenceNumber,
  to,
}: {
  versionId: string;
  sequenceNumber: number;
  to: string;
}) {
  return (
    <CellWithControlsWrap controls={<CopyToClipboardButton text={versionId} />}>
      <Link to={to} title={versionId}>
        {`v${sequenceNumber}`}
      </Link>
    </CellWithControlsWrap>
  );
}
