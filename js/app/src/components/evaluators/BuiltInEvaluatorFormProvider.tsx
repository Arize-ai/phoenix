import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { FormProvider, useForm, useFormContext } from "react-hook-form";

import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext/useEvaluatorStore";
import type { EvaluatorInputMapping } from "@phoenix/types";

/**
 * Holds a built-in evaluator's arguments in one form, writes each change to
 * the evaluator store, and validates the form on save.
 */
export const BuiltInEvaluatorFormProvider = ({
  children,
}: {
  children: ReactNode;
}) => {
  const store = useEvaluatorStoreInstance();
  const [initialInputMapping] = useState(
    () => store.getState().evaluator.inputMapping
  );
  const form = useForm<EvaluatorInputMapping>({
    defaultValues: {
      pathMapping: initialInputMapping.pathMapping,
      literalMapping: initialInputMapping.literalMapping,
    },
    mode: "onChange",
  });
  const { subscribe, trigger } = form;
  useEffect(
    () =>
      store
        .getState()
        .registerValidator("builtInEvaluatorArguments", () => trigger()),
    [store, trigger]
  );
  useEffect(() => {
    return subscribe({
      formState: { values: true },
      callback({ values }) {
        const { setPathMapping, setLiteralMapping } = store.getState();
        setPathMapping({ ...values.pathMapping });
        setLiteralMapping({ ...values.literalMapping });
      },
    });
  }, [subscribe, store]);
  return <FormProvider {...form}>{children}</FormProvider>;
};

export const useBuiltInEvaluatorForm = () =>
  useFormContext<EvaluatorInputMapping>();
