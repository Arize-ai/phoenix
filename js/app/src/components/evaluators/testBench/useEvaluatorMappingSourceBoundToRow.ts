import { useEffect, useEffectEvent, useMemo } from "react";

import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";
import type {
  EvaluatorMappingSource,
  EvaluatorRecordKind,
} from "@phoenix/types";
import { isStringKeyedObject } from "@phoenix/typeUtils";

/**
 * Binds the mapping source to the open row's context, so the input mapping is
 * authored and diagnosed against the value a Run would actually send.
 *
 * The row object is rebuilt every render, and a session keeps its key while its
 * context changes under it — a refresh, a preview-window change, or a load-more
 * can all return a new transcript for the same row. Keying on what the context
 * says rather than on the row's identity follows the value, not the row.
 *
 * The record kind comes from the list the row renders in and is bound with the
 * context, so a target switch that remounts a cached list binds a record the
 * store reads as what it is, whichever of this and the target's record kind
 * effect runs first.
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
 * Whether a record's context has the shape every mapping source shares. The
 * record kind is the caller's to declare: span and session sources are
 * structurally identical.
 */
export function hasEvaluatorMappingSourceShape<
  TRecordKind extends EvaluatorRecordKind,
>(value: unknown): value is EvaluatorMappingSource<TRecordKind> {
  return isStringKeyedObject(value) && isStringKeyedObject(value.metadata);
}
