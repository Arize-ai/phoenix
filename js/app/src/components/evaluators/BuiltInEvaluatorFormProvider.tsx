import type { ReactNode } from "react";
import { useEffect } from "react";
import { FormProvider, useForm, useFormContext } from "react-hook-form";

import {
  useEvaluatorStore,
  useEvaluatorStoreInstance,
} from "@phoenix/contexts/EvaluatorContext/useEvaluatorStore";
import type { EvaluatorInputMapping } from "@phoenix/types";

export type BuiltInEvaluatorFormValues = EvaluatorInputMapping;

/**
 * One form over a built-in evaluator's input mapping, shared by its inputs in
 * the mapping dock and its settings in the form body, and written back to the
 * evaluator store on every change. A single form keeps the two from writing
 * stale copies of each other's values to the store.
 */
export const BuiltInEvaluatorFormProvider = ({
  children,
}: {
  children: ReactNode;
}) => {
  const store = useEvaluatorStoreInstance();
  const { pathMapping, literalMapping } = useEvaluatorStore(
    (state) => state.evaluator.inputMapping
  );
  const form = useForm<BuiltInEvaluatorFormValues>({
    defaultValues: { pathMapping, literalMapping },
    mode: "onChange",
  });
  const subscribe = form.subscribe;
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
  useFormContext<BuiltInEvaluatorFormValues>();

/**
 * Registers the evaluator's required fields with the store, so saving
 * validates them wherever they are rendered.
 */
export const useBuiltInEvaluatorValidator = ({
  validatorKey,
  fieldNames,
}: {
  validatorKey: string;
  /**
   * Both the path and literal name of each input: only the mounted one is
   * registered with the form, so triggering both is safe. Keep it a module
   * constant so the validator isn't re-registered every render.
   */
  fieldNames: readonly `${"pathMapping" | "literalMapping"}.${string}`[];
}) => {
  const store = useEvaluatorStoreInstance();
  const { trigger } = useBuiltInEvaluatorForm();
  useEffect(() => {
    return store
      .getState()
      .registerValidator(validatorKey, () => trigger([...fieldNames]));
  }, [store, trigger, validatorKey, fieldNames]);
};
