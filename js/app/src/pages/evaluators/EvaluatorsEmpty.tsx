import type { EmptyStateActionItem } from "@phoenix/components/core/empty";
import { EmptyState, EmptyStateGraphic } from "@phoenix/components/core/empty";
import { PHOENIX_DOCUMENTATION_LINKS } from "@phoenix/constants";

type EvaluatorsEmptyScope = "project" | "dataset" | "all";

type EvaluatorsEmptyContent = {
  description: string;
  docsHref: string;
  links: EmptyStateActionItem[];
};

const EVALUATORS_EMPTY_CONTENT = {
  project: {
    description:
      "Add evaluators to a project to score its spans, traces, and sessions as they arrive.",
    docsHref: PHOENIX_DOCUMENTATION_LINKS.projectEvaluators,
    links: [
      {
        kind: "internal-link",
        to: "/projects",
        variant: "primary",
        children: "Projects",
      },
    ],
  },
  dataset: {
    description:
      "Add evaluators to a dataset to score every Playground experiment run on it.",
    docsHref: PHOENIX_DOCUMENTATION_LINKS.serverEvals,
    links: [
      {
        kind: "internal-link",
        to: "/datasets",
        variant: "primary",
        children: "Datasets",
      },
    ],
  },
  all: {
    description:
      "Add evaluators to a project to score live traces, or to a dataset to score experiments.",
    docsHref: PHOENIX_DOCUMENTATION_LINKS.serverEvals,
    links: [
      {
        kind: "internal-link",
        to: "/projects",
        children: "Projects",
      },
      {
        kind: "internal-link",
        to: "/datasets",
        children: "Datasets",
      },
    ],
  },
} satisfies Record<EvaluatorsEmptyScope, EvaluatorsEmptyContent>;

export function EvaluatorsEmpty({ scope }: { scope: EvaluatorsEmptyScope }) {
  const { description, docsHref, links } = EVALUATORS_EMPTY_CONTENT[scope];
  return (
    <EmptyState
      graphic={<EmptyStateGraphic variant="evaluator" />}
      description={description}
      action={{
        type: "strip",
        items: [{ kind: "link", label: "Docs", href: docsHref }, ...links],
      }}
    />
  );
}
