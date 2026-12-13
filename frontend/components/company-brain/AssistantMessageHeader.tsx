
import { memo } from "react";

import { INITIAL_ASSISTANT_MESSAGE_ID, type Message } from "@/lib/company-brain-utils";

type AssistantMessageHeaderProps = {
  message: Message;
};

const AssistantMessageHeaderComponent = ({ message }: AssistantMessageHeaderProps) => (
  <div className="mb-2 flex items-center gap-2 text-sm font-medium text-foreground">
    {message.id !== INITIAL_ASSISTANT_MESSAGE_ID ? (
      <img
        src="/company-brain-icon.png"
        alt=""
        className="h-5 w-5 rounded-full object-cover"
        loading="lazy"
      />
    ) : null}

    <span>Company Brain</span>
  </div>
);

export const AssistantMessageHeader = memo(AssistantMessageHeaderComponent);
