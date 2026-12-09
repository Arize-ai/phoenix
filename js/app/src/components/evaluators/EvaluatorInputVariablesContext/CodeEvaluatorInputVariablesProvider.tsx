import type { PropsWithChildren } from "react";

import { EvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/EvaluatorInputVariablesProvider";

export const CodeEvaluatorInputVariablesProvider = ({
  children,
  variables,
}: PropsWithChildren<{
  variables: string[];
}>) => {
  return (
    <EvaluatorInputVariablesProvider variables={variables}>
      {children}
    </EvaluatorInputVariablesProvider>
  );
};
