"use client";

import React from "react";

interface Props {
  onClick: () => void;
  visible: boolean;
}

export default function ScrollToBottomButton({ onClick, visible }: Props) {
  if (!visible) return null;

  return (
    <button
      onClick={onClick}
      className="fixed bottom-32 right-12 z-50 p-3 rounded-full shadow-xl 
      bg-white hover:bg-gray-100 transition-all border border-gray-200"
    >
      ↓
    </button>
  );
}
