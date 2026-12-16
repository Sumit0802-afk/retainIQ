"use client";

import { useState } from "react";
import { History, SquarePen, Trash2 } from "lucide-react";
import { useAssistant } from "@/components/assistant/assistant-provider";
import { ChatInput } from "@/components/assistant/chat-input";
import { ChatMessages } from "@/components/assistant/chat-messages";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";

const timeFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

function ChatHistory({ onPick }: { onPick?: () => void }) {
  const { conversations, active, select, remove } = useAssistant();
  const sorted = [...conversations].sort((a, b) => b.updatedAt - a.updatedAt);
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="p-3"><Button variant="outline" className="w-full" onClick={() => { select(null); onPick?.(); }}><SquarePen />New chat</Button></div>
      {sorted.length === 0 ? (
        <p className="px-5 py-4 text-muted-foreground">Your chats appear here once you ask a question.</p>
      ) : (
        <ul className="scroll-slim min-h-0 flex-1 overflow-y-auto px-2 pb-3">
          {sorted.map((c) => (
            <li key={c.id} className={cn("group flex items-center rounded-lg hover:bg-raised/60", active?.id === c.id && "bg-raised hover:bg-raised")}>
              <button type="button" aria-current={active?.id === c.id ? "true" : undefined} onClick={() => { select(c.id); onPick?.(); }} className="min-w-0 flex-1 rounded-lg px-3 py-2 text-left focus-visible:outline-offset-[-2px]">
                <span className="block truncate">{c.title}</span>
                <span className="block text-sm text-subtle">{timeFormat.format(c.updatedAt)}</span>
              </button>
              <Button variant="ghost" size="icon-sm" aria-label={`Delete chat: ${c.title}`} className="mr-1.5 opacity-0 focus-visible:opacity-100 group-hover:opacity-100 pointer-coarse:opacity-100" onClick={() => remove(c.id)}><Trash2 /></Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function AssistantView() {
  const [historyOpen, setHistoryOpen] = useState(false);
  const { active } = useAssistant();
  return (
    <Card className="flex h-[calc(100dvh-6.5rem)] min-h-96 overflow-hidden">
      <aside aria-label="Chat history" className="hidden w-72 shrink-0 flex-col border-r md:flex"><ChatHistory /></aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-14 shrink-0 items-center justify-between gap-3 border-b px-4">
          <h1 className="truncate text-[1.0625rem] font-semibold">{active?.title ?? "AI Assistant"}</h1>
          <Button variant="outline" size="sm" className="md:hidden" onClick={() => setHistoryOpen(true)}><History />Chats</Button>
        </div>
        <ChatMessages wide />
        <ChatInput wide />
      </div>
      <Dialog open={historyOpen} onOpenChange={setHistoryOpen} title="Chats" kind="sheet-left"><ChatHistory onPick={() => setHistoryOpen(false)} /></Dialog>
    </Card>
  );
}
