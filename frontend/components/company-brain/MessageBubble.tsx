import { memo } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import type { Message } from "@/lib/company-brain-utils";
import { AssistantMessageExtras } from "@/components/company-brain/AssistantMessageExtras";
import { AssistantMessageHeader } from "@/components/company-brain/AssistantMessageHeader";

type MessageBubbleProps = {
  message: Message;
  timestamp: string;
  renderPlanMessage?: (message: Message) => React.ReactNode;
};

const CompanyBrainAvatar = ({ pulse = false }: { pulse?: boolean }) => (
  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-sky-100 bg-white shadow-sm">
    <img
      src="/company-brain-icon.png"
      alt=""
      className={`h-7 w-7 rounded-full object-cover ${pulse ? "animate-pulse" : ""}`}
      loading="lazy"
    />
  </div>
);

const MessageBubbleComponent = ({
  message,
  timestamp,
  renderPlanMessage,
}: MessageBubbleProps) => {
  if (message.role === "user") {
    return (
      <div className="flex items-end gap-2 ml-auto pr-4 max-w-[90%] justify-end">
        <div className="text-[11px] text-muted-foreground">{timestamp}</div>

        <div className="rounded-xl bg-blue-500 text-white px-3 py-2 max-w-[80%] border border-blue-500/30">
          <span className="text-[12px] leading-relaxed">{message.content}</span>
        </div>
      </div>
    );
  }

  if (message.category === "thinking") {
    return (
      <div className="flex items-start gap-3 pl-2 max-w-[90%]">
        <CompanyBrainAvatar pulse />

        <div className="space-y-1">
          <div className="rounded-xl bg-white px-3 py-2 border border-slate-200 max-w-[80%]">
            <AssistantMessageHeader message={message} />
            <div className="rounded-lg border border-sky-100 bg-sky-50 p-3">
              <div className="mb-2 flex items-center gap-2">
                <CompanyBrainAvatar pulse />
                <span className="text-[12px] font-medium text-sky-900">
                  Company Brain is structuring the answer<span className="typing-dot" />
                </span>
              </div>
              <div className="prose prose-sm max-w-none text-sky-800 leading-relaxed">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {message.content}
                </ReactMarkdown>
              </div>
            </div>
          </div>

          <div className="text-[11px] text-muted-foreground mt-1">
            {timestamp}
          </div>
        </div>
      </div>
    );
  }

  const isPlanMessage = message.category === "plan";

  return (
    <div className="flex items-start gap-3 pl-2 max-w-[90%]">
      <CompanyBrainAvatar />

      <div className="space-y-1">
        <div className="rounded-xl bg-white px-3 py-2 border border-slate-200 max-w-[80%]">
          <AssistantMessageHeader message={message} />
          {isPlanMessage && renderPlanMessage ? (
            renderPlanMessage(message)
          ) : (
            <>
              <div className="prose prose-sm max-w-none leading-relaxed">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {message.content}
                </ReactMarkdown>
              </div>
              <AssistantMessageExtras message={message} />
            </>
          )}
        </div>

        {timestamp ? (
          <div className="text-[11px] text-muted-foreground mt-1">
            {timestamp}
          </div>
        ) : null}
      </div>
    </div>
  );
};

export const MessageBubble = memo(MessageBubbleComponent);
