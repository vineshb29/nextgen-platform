"use client";

import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { summarizeMessage } from "../utils/summarizer";

interface Props {
  id: string;
  content: string;
}

export default function CollapsibleMessage({ id, content }: Props) {
  const [expanded, setExpanded] = useState(false);

  const summary = summarizeMessage(content);

  return (
    <div className="w-full bg-gray-50 p-3 rounded-md my-4 border border-gray-200 message-animate">
      {/* Summary Header */}
      <div
        className="cursor-pointer mb-2 flex justify-between items-center"
        onClick={() => setExpanded((prev) => !prev)}
        data-message-id={id}
      >
        <span className="font-semibold text-gray-700">{summary}</span>
        <span className="text-gray-500">{expanded ? "▲" : "▼"}</span>
      </div>

      {/* Full Content */}
      {expanded && (
        <div className="mt-2 prose prose-sm max-w-none text-gray-800">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
        </div>
      )}
    </div>
  );
}
