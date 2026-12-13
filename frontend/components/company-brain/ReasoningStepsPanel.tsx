import { memo } from "react";
import { Brain, Check, Loader2, Sparkles } from "lucide-react";

type ReasoningStepsPanelProps = {
  steps: string[];
  activeStep: string | null;
  isVisible: boolean;
};

const ReasoningStepsPanelComponent = ({
  steps,
  activeStep,
  isVisible,
}: ReasoningStepsPanelProps) => {
  if (!isVisible || steps.length === 0) return null;

  return (
    <div className="flex items-start gap-3 pl-2 max-w-[90%]">
      <div className="h-7 w-7 rounded-full bg-sky-50 flex items-center justify-center border border-sky-100">
        <Brain className="h-3.5 w-3.5 text-sky-600" />
      </div>

      <div className="rounded-xl border border-sky-100 bg-white/80 px-4 py-3 shadow-sm max-w-[80%]">
        <div className="flex items-center gap-2 text-xs font-semibold text-sky-700">
          <Sparkles className="h-4 w-4" />
          <span>Reasoning Steps</span>
        </div>
        <div className="mt-2 space-y-2 text-[12px] text-slate-600">
          {steps.map((step, index) => {
            const activeIndex = activeStep
              ? steps.indexOf(activeStep)
              : -1;
            const isActive = index === activeIndex;
            const isDone = activeIndex > -1 && index < activeIndex;
            return (
              <div key={`${step}-${index}`} className="flex items-center gap-2">
                {isActive ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-sky-600" />
                ) : (
                  <Check
                    className={`h-3.5 w-3.5 ${
                      isDone ? "text-emerald-600" : "text-slate-300"
                    }`}
                  />
                )}
                <span
                  className={
                    isActive ? "text-sky-700 font-medium" : "text-slate-600"
                  }
                >
                  {step}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export const ReasoningStepsPanel = memo(ReasoningStepsPanelComponent);
