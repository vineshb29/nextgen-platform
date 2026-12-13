import { memo } from "react";

import type { Message } from "@/lib/company-brain-utils";
import { MessageBubble } from "@/components/company-brain/MessageBubble";

type MessageListProps = {
  messages: Message[];
  initialAssistantMessage: string;
  initialAssistantMessageId: string;
  formatMessageTime: (value?: Date | null) => string;
  renderPlanMessage?: (message: Message) => React.ReactNode;
  previewHtml?: string | null;
};

const MessageListComponent = ({
  messages,
  initialAssistantMessage,
  initialAssistantMessageId,
  formatMessageTime,
  renderPlanMessage,
  previewHtml,
}: MessageListProps) => {
  const visibleMessages = messages.filter((message) => message.role !== "system");
  const hasRenderableMessages = visibleMessages.length > 0;

  return (
    <div className="space-y-4 w-full px-2">
      {!hasRenderableMessages && (
        <div className="flex items-start gap-3 pl-2 max-w-[90%]">
          <div className="rounded-xl bg-white px-3 py-2 border border-slate-200 max-w-[80%]">
            <div className="text-[12px] leading-relaxed text-slate-700">
              {initialAssistantMessage}
            </div>
          </div>
        </div>
      )}

      {visibleMessages.map((message) => {
        const timestamp =
          message.id === initialAssistantMessageId
            ? ""
            : formatMessageTime(message.timestamp);

        return (
          <MessageBubble
            key={message.id}
            message={message}
            timestamp={timestamp}
            renderPlanMessage={renderPlanMessage}
          />
        );
      })}

      {previewHtml ? (
        <div className="rounded-xl bg-white/90 p-4 border border-slate-200 max-w-[80%]">
          <h4 className="mb-2 text-[13px] font-semibold text-sky-700">
            Slide Preview
          </h4>

          <div
            className="prose max-w-none [&_.slide-preview]:mb-4 [&_.slide-preview:last-child]:mb-0 [&_.slide-preview__header]:flex [&_.slide-preview__header]:items-baseline [&_.slide-preview__title]:ml-2 [&_.slide-preview__narrative>p]:mb-2 [&_.slide-preview__narrative>p:last-child]:mb-0 [&_.slide-preview__payload]:list-disc [&_.slide-preview__payload]:pl-5"
            dangerouslySetInnerHTML={{ __html: previewHtml }}
          />
        </div>
      ) : null}
    </div>
  );
};

export const MessageList = memo(MessageListComponent);
