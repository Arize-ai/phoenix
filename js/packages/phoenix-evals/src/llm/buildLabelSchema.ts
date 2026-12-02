import { z } from "zod";

/**
 * Build the schema that constrains a classification label to the given
 * labels, so providers with strict structured outputs can only return one of
 * them. Labels without descriptions become a plain `enum`. When any label has
 * a description, each label becomes a described `const` in an `anyOf`, so the
 * model sees what every label means.
 *
 * @param labels - each label mapped to its description, or `null` for none;
 * must contain at least one label
 */
export function buildLabelSchema(
  labels: Readonly<Record<string, string | null>>
): z.ZodType<string> {
  const labelEntries = Object.entries(labels);
  const hasDescriptions = labelEntries.some(
    ([, description]) => description !== null
  );
  if (!hasDescriptions) {
    return z.enum(Object.keys(labels) as [string, ...string[]]);
  }
  const [firstLabelSchema, ...otherLabelSchemas] = labelEntries.map(
    ([label, description]) =>
      description === null
        ? z.literal(label)
        : z.literal(label).describe(description)
  );
  if (firstLabelSchema === undefined) {
    throw new Error("At least one label is required.");
  }
  return otherLabelSchemas.length === 0
    ? firstLabelSchema
    : z.union([firstLabelSchema, ...otherLabelSchemas]);
}
