"use client";

import { useEffect, useState, RefObject } from "react";

export function useChatScroll(
  containerRef: RefObject<HTMLDivElement | null>,
  offset: number = 200
) {
  const [showScrollButton, setShowScrollButton] = useState(false);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const handleScroll = () => {
      const nearBottom =
        container.scrollHeight -
          container.scrollTop -
          container.clientHeight <
        offset;

      setShowScrollButton(!nearBottom);
    };

    container.addEventListener("scroll", handleScroll);
    return () => container.removeEventListener("scroll", handleScroll);
  }, [containerRef, offset]);

  const scrollToBottom = () => {
    const container = containerRef.current;
    if (container) {
      container.scrollTo({
        top: container.scrollHeight,
        behavior: "smooth",
      });
    }
  };

  return { showScrollButton, scrollToBottom };
}
