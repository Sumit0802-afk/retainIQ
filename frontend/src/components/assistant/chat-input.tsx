"use client";

import { useState, type KeyboardEvent } from "react";
import { SendHorizontal } from "lucide-react";
import { useAssistant } from "@/components/assistant/assistant-provider";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { isMock } from "@/services/client";

export function ChatInput({ wide }: { wide?: boolean }) {
  const { send, pending } = useAssistant();
  const [text, setText] = useState("");
  const ready = text.trim().length > 0 && !pending;

  function submit() {
    if (!ready) return;
    send(text);
    setText("");
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <div className="border-t p-3">
      <form onSubmit={(event) => { event.preventDefault(); submit(); }} className={cn(wide && "mx-auto max-w-3xl")}>
        <div className="flex items-end gap-2 rounded-xl border border-border-strong bg-background/60 p-1.5 pl-3.5 focus-within:border-primary-text">
          <textarea
            aria-label="Message the assistant"
            rows={1}
            maxLength={500}
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Ask a question"
            className="field-sizing-content max-h-32 min-h-9 min-w-0 flex-1 resize-none bg-transparent py-2 leading-5 outline-none pointer-coarse:text-base placeholder:text-subtle"
          />
          <Button type="submit" size="icon" aria-label="Send message" disabled={!ready}><SendHorizontal /></Button>
        </div>
        {isMock && <p className="mt-2 text-center text-sm text-subtle">Scripted sample replies. No AI model is connected.</p>}
      </form>
    </div>
  );
}
