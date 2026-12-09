import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { FormProvider, useForm, useFormContext } from "react-hook-form";

import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext/useEvaluatorStore";
import type { EvaluatorInputMapping } from "@phoenix/types";

/**
 * One form over a built-in evaluator's arguments, written back to the
 * evaluator store's input mapping on every change and validated on save.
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
  // trigger() skips fields that aren't mounted, such as the inactive Path or
  // Text field of each input.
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
