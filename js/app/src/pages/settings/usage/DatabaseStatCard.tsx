import { graphql, useFragment } from "react-relay";

import { Card, View } from "@phoenix/components";

import type { DatabaseStatCard_query$key } from "./__generated__/DatabaseStatCard_query.graphql";
import { sumTableBytes } from "./databaseSize";
import { DatabaseUsage } from "./DatabaseUsage";

/**
 * The space the database uses, out of its capacity when one is set.
 */
export function DatabaseStatCard({
  query,
}: {
  query: DatabaseStatCard_query$key;
}) {
  const data = useFragment<DatabaseStatCard_query$key>(
    graphql`
      fragment DatabaseStatCard_query on Query {
        dbTableStats {
          numBytes
        }
        dbStorageCapacityBytes
      }
    `,
    query
  );
  return (
    <Card title="Database">
      <View padding="size-200">
        <DatabaseUsage
          usedBytes={sumTableBytes(data.dbTableStats)}
          capacityBytes={data.dbStorageCapacityBytes ?? null}
        />
      </View>
    </Card>
  );
}
