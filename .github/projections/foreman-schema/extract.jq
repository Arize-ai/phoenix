def table_id: "table:" + (. | @uri);

def child_id($table; $kind):
  "\($kind):\($table)/\(.name | @uri)";

def table_entity:
  {id: (.name | table_id), kind: "table", label: .name, data: {type}};

def column_entity($table):
  {
    id: child_id($table; "column"),
    kind: "column",
    label: .name,
    data: {table: $table, type, nullable, default}
  };

def constraint_entity($table; $type):
  {
    id: child_id($table; "constraint"),
    kind: "constraint",
    label: .name,
    data: {
      table: $table,
      type: $type,
      columns: (.columns // []),
      definition: .def
    }
  };

def table_children:
  (.name | table_id) as $table
  # Postgres 18 also reports each NOT NULL column as a constraint; columns already carry nullable.
  | ((.constraints // []) | map(select(.type != "n"))) as $constraints
  | [
      (.columns[] | column_entity($table)),
      ($constraints[] | constraint_entity($table; (.type | ascii_downcase | gsub(" "; "-")))),
      # Postgres reports the indexes that enforce keys alongside standalone indexes.
      ((.indexes // [])[] | select(.name as $name | all($constraints[]; .name != $name))
        | constraint_entity($table; "index"))
    ];

def foreign_keys($table_names):
  (.name | table_id) as $table
  | (.constraints // [])[]
  | select(.type == "FOREIGN KEY" and (.referenced_table as $target | $table_names | index($target) != null))
  | {
      id: child_id($table; "foreign-key"),
      kind: "foreign-key",
      from: $table,
      to: (.referenced_table | table_id),
      data: {columns, principalColumns: .referenced_columns}
    };

# dbmate's bookkeeping table is not part of Foreman's data model.
.tables |= map(select(.name != "public.schema_migrations"))
| (.tables | map(.name)) as $table_names
| [.tables[] | table_children[]] as $children
| {
  protocolVersion: 0,
  schema: "database/v0",
  entities: ([.tables[] | table_entity] + $children | sort_by(.id)),
  relationships: ([
    ($children[] | {id: ("contains:" + .id), kind: "contains", from: .data.table, to: .id}),
    (.tables[] | foreign_keys($table_names))
  ] | sort_by(.id))
}
