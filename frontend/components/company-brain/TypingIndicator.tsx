import { memo } from "react";
import { Brain } from "lucide-react";

type TypingIndicatorProps = {
  isVisible: boolean;
  thinkingMode: boolean;
  currentStreamingText?: string | null;
};

const TypingIndicatorComponent = ({
  isVisible,
  thinkingMode,
  currentStreamingText,
}: TypingIndicatorProps) => {
  if (!isVisible) return null;

  return (
    <div className="flex items-start gap-3 pl-2 max-w-[90%]">
      <div className="h-7 w-7 rounded-full bg-blue-50 flex items-center justify-center border border-blue-100">
        <Brain className="h-3.5 w-3.5 text-blue-600 animate-pulse" />
      </div>

      <div className="rounded-xl bg-white px-3 py-2 border border-slate-200 max-w-[80%] text-[12px]">
        <span className="animate-pulse typing-dot" />{" "}
        {currentStreamingText ||
          (thinkingMode ? "Thinking deeply..." : "Preparing response...")}
      </div>
    </div>
  );
};

export const TypingIndicator = memo(TypingIndicatorComponent);
