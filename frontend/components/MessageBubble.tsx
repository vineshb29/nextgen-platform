"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface Props {
  role: "user" | "assistant";
  content: string;
  children?: React.ReactNode;
}

export default function MessageBubble({ role, content, children }: Props) {
  return (
    <div
      className={`
        message-animate my-3 p-4 rounded-xl w-full max-w-[95%] sm:max-w-[90%] lg:max-w-[85%] 2xl:max-w-[70%]
        ${role === "assistant" ? "bg-gray-100 text-gray-900" : "bg-blue-500 text-white ml-auto"}
      `}
    >
      {children ? (
        children
      ) : (
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
      )}
    </div>
  );
}
