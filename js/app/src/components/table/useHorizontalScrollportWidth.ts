import { useLayoutEffect, useRef, useState } from "react";

const HORIZONTALLY_SCROLLING_OVERFLOW = /^(auto|scroll)$/;

function getHorizontalScrollParent(element: Element): Element {
  let ancestor = element.parentElement;
  while (ancestor) {
    const { overflowX } = getComputedStyle(ancestor);
    if (HORIZONTALLY_SCROLLING_OVERFLOW.test(overflowX)) {
      return ancestor;
    }
    ancestor = ancestor.parentElement;
  }
  return document.scrollingElement ?? document.documentElement;
}

/**
 * Tracks the visible width of the nearest horizontally scrolling ancestor of
 * the referenced element, excluding its scrollbar.
 */
export function useHorizontalScrollportWidth<T extends Element>() {
  const ref = useRef<T>(null);
  const [scrollportWidth, setScrollportWidth] = useState<number | null>(null);

  useLayoutEffect(() => {
    const element = ref.current;
    if (!element) {
      return undefined;
    }
    const scrollParent = getHorizontalScrollParent(element);
    const updateScrollportWidth = () =>
      setScrollportWidth(scrollParent.clientWidth);
    updateScrollportWidth();
    const resizeObserver = new ResizeObserver(updateScrollportWidth);
    resizeObserver.observe(scrollParent);
    return () => resizeObserver.disconnect();
  }, []);

  return { ref, scrollportWidth };
}
