"use client";

import Link from "next/link";
import { Maximize2, MessageCircle, SquarePen, X } from "lucide-react";
import { useAssistant } from "@/components/assistant/assistant-provider";
import { ChatInput } from "@/components/assistant/chat-input";
import { ChatMessages } from "@/components/assistant/chat-messages";
import { Button } from "@/components/ui/button";

export function ChatPanel({ onClose }: { onClose?: () => void }) {
  const { active, select } = useAssistant();
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex h-14 shrink-0 items-center gap-2.5 border-b pl-4 pr-2.5">
        <MessageCircle className="size-[1.125rem] text-primary-text" aria-hidden />
        <h2 className="mr-auto text-[1.0625rem] font-semibold">AI Assistant</h2>
        <div className="flex">
          {active && <Button variant="ghost" size="icon-sm" aria-label="New chat" title="New chat" onClick={() => select(null)}><SquarePen /></Button>}
          <Button asChild variant="ghost" size="icon-sm"><Link href="/assistant" aria-label="Open full page" title="Open full page"><Maximize2 /></Link></Button>
          {onClose && <Button variant="ghost" size="icon-sm" aria-label="Close assistant" onClick={onClose}><X /></Button>}
        </div>
      </div>
      <ChatMessages />
      <ChatInput />
    </div>
  );
}
