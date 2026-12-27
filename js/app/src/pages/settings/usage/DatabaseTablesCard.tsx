import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import { Card, View } from "@phoenix/components";

import type { DatabaseTablesCard_query$key } from "./__generated__/DatabaseTablesCard_query.graphql";
import { rankTableSizes, sumTableBytes } from "./databaseSize";
import { DatabaseTableBreakdown } from "./DatabaseTableBreakdown";

/**
 * The space each table of the database uses. Renders nothing when the
 * database reports only its total size, as SQLite does.
 */
export function DatabaseTablesCard({
  query,
}: {
  query: DatabaseTablesCard_query$key;
}) {
  const data = useFragment<DatabaseTablesCard_query$key>(
    graphql`
      fragment DatabaseTablesCard_query on Query {
        dbTableStats {
          tableName
          numBytes
        }
        dbStorageCapacityBytes
      }
    `,
    query
  );
  const tableSizes = useMemo(
    () => rankTableSizes({ tableStats: data.dbTableStats }),
    [data.dbTableStats]
  );
  if (data.dbTableStats.length < 2) {
    return null;
  }
  return (
    <Card title="Database by table" subTitle="Including indexes">
      <View padding="size-200">
        <DatabaseTableBreakdown
          tableSizes={tableSizes}
          usedBytes={sumTableBytes(data.dbTableStats)}
          capacityBytes={data.dbStorageCapacityBytes ?? null}
        />
      </View>
    </Card>
  );
}
