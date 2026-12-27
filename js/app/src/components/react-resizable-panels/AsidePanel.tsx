import { type ReactNode, Suspense, useEffect, useRef } from "react";
import type { PanelImperativeHandle } from "react-resizable-panels";
import { Panel, Separator } from "react-resizable-panels";

import { ErrorBoundary, TextErrorBoundaryFallback } from "@phoenix/components";
import { compactResizeHandleCSS } from "@phoenix/components/resize";

const ASIDE_PANEL_DEFAULT_SIZE_PIXELS = 360;
const ASIDE_PANEL_MIN_SIZE_PIXELS = 320;
const ASIDE_PANEL_MAX_SIZE_PIXELS = 600;

/**
 * A resizable, collapsible aside at the end of a horizontal `Group`: the drag
 * separator, the panel, and the error/suspense boundaries around its content.
 * Dragging the panel shut or open reports back through `onIsOpenChange`, so
 * `isOpen` stays the one source of truth.
 */
export function AsidePanel({
  isOpen,
  onIsOpenChange,
  fallback,
  defaultSize = ASIDE_PANEL_DEFAULT_SIZE_PIXELS,
  minSize = ASIDE_PANEL_MIN_SIZE_PIXELS,
  maxSize = ASIDE_PANEL_MAX_SIZE_PIXELS,
  children,
}: {
  isOpen: boolean;
  onIsOpenChange: (isOpen: boolean) => void;
  /**
   * Shown while the content suspends
   */
  fallback: ReactNode;
  /** The panel's width in pixels when first shown. */
  defaultSize?: number;
  /** The narrowest the panel can be dragged, in pixels. */
  minSize?: number;
  /** The widest the panel can be dragged, in pixels. */
  maxSize?: number;
  children: ReactNode;
}) {
  const panelRef = useRef<PanelImperativeHandle>(null);
  // The panel reports its initial size before `isOpen` is applied to it, which
  // must not be mistaken for a drag
  const didSyncFromIsOpenRef = useRef(false);
  useEffect(() => {
    const panel = panelRef.current;
    if (!panel) return;
    if (isOpen && panel.isCollapsed()) {
      panel.expand();
    } else if (!isOpen && !panel.isCollapsed()) {
      panel.collapse();
    }
    didSyncFromIsOpenRef.current = true;
  }, [isOpen]);
  const onResize = (panelSize: { asPercentage: number }) => {
    if (!didSyncFromIsOpenRef.current) return;
    const shouldBeOpen = panelSize.asPercentage > 0;
    if (shouldBeOpen !== isOpen) {
      onIsOpenChange(shouldBeOpen);
    }
  };
  return (
    <>
      <Separator
        css={compactResizeHandleCSS}
        disabled={!isOpen}
        style={isOpen ? undefined : { display: "none" }}
      />
      <Panel
        panelRef={panelRef}
        defaultSize={defaultSize}
        collapsedSize={0}
        minSize={minSize}
        maxSize={maxSize}
        collapsible
        onResize={onResize}
      >
        {isOpen ? (
          <ErrorBoundary fallback={TextErrorBoundaryFallback}>
            <Suspense fallback={fallback}>{children}</Suspense>
          </ErrorBoundary>
        ) : null}
      </Panel>
    </>
  );
}
