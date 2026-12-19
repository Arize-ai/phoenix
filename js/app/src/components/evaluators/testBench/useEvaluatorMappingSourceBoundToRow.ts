import { useEffect, useEffectEvent, useMemo } from "react";

import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";
import type {
  EvaluatorMappingSource,
  EvaluatorRecordKind,
} from "@phoenix/types";
import { isStringKeyedObject } from "@phoenix/typeUtils";

/**
 * Sets the store's mapping source to the focused row's context, so the input
 * mapping is suggested and checked against the data a test would send.
 *
 * Syncs on the serialized context rather than the row object: the row is
 * rebuilt every render, and a session can keep its key while its context
 * changes (after a refresh, preview-window change, or load-more).
 *
 * The record kind is set together with the context, so the store never pairs a
 * context with the wrong kind when switching targets, whichever effect runs
 * first.
 */
export function useEvaluatorMappingSourceBoundToRow<
  TRecordKind extends EvaluatorRecordKind,
>({
  recordKind,
  rowKey,
  context,
}: {
  recordKind: TRecordKind;
  rowKey: string | null;
  context: unknown;
}) {
  const evaluatorStore = useEvaluatorStoreInstance();
  const contextIdentity = useMemo(
    () => (context == null ? null : JSON.stringify(context)),
    [context]
  );
  const syncMappingSource = useEffectEvent(() => {
    if (hasEvaluatorMappingSourceShape<TRecordKind>(context)) {
      evaluatorStore.getState().setEvaluatorMappingSource({
        recordKind,
        source: context,
        recordKey: rowKey,
      });
    }
  });
  useEffect(() => {
    syncMappingSource();
  }, [recordKind, rowKey, contextIdentity]);
}

/**
 * Whether a value has the shape shared by all mapping sources. The caller
 * supplies the record kind, since span and session sources look the same.
 */
export function hasEvaluatorMappingSourceShape<
  TRecordKind extends EvaluatorRecordKind,
>(value: unknown): value is EvaluatorMappingSource<TRecordKind> {
  return isStringKeyedObject(value) && isStringKeyedObject(value.metadata);
}
