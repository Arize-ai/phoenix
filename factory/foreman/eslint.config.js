import js from "@eslint/js";
import safeql from "@ts-safeql/eslint-plugin/config";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

const databaseUrl = process.env.SAFEQL_DATABASE_URL ?? process.env.DATABASE_URL;
if (!databaseUrl) throw new Error("Set SAFEQL_DATABASE_URL to a migrated database before linting.");

export default defineConfig({
  files: ["{src,scripts,tests}/**/*.ts"],
  extends: [
    js.configs.recommended,
    tseslint.configs.strictTypeChecked,
    tseslint.configs.stylisticTypeChecked,
    safeql.configs.connections({ databaseUrl, targets: [{ tag: "sql", transform: "{type}[]" }] }),
  ],
  languageOptions: { parserOptions: { projectService: true } },
  linterOptions: { reportUnusedDisableDirectives: "error", reportUnusedInlineConfigs: "error" },
  rules: {
    "@typescript-eslint/consistent-type-imports": ["error", { fixStyle: "inline-type-imports" }],
    "@typescript-eslint/explicit-function-return-type": "error",
    "@typescript-eslint/no-unsafe-type-assertion": "error",
    "@typescript-eslint/strict-boolean-expressions": ["error", { allowString: false, allowNumber: false }],
    "@typescript-eslint/switch-exhaustiveness-check": "error",
  },
});
