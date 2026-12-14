import safeql from "@ts-safeql/eslint-plugin/config";
import tseslint from "typescript-eslint";

const databaseUrl = process.env.SAFEQL_DATABASE_URL ?? process.env.DATABASE_URL;
if (!databaseUrl) throw new Error("Set SAFEQL_DATABASE_URL to a migrated database before linting.");

export default tseslint.config(
  { files: ["src/**/*.ts"], languageOptions: { parser: tseslint.parser, parserOptions: { projectService: true } } },
  { files: ["src/**/*.ts"], ...safeql.configs.connections({ databaseUrl, targets: [{ tag: "sql", transform: "{type}[]" }] }) },
);
