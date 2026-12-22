"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import { RotateCcw } from "lucide-react";
import { useAssistant } from "@/components/assistant/assistant-provider";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { SUGGESTED_QUESTIONS } from "@/services/assistant";
import type { ChatMessage, ChatTable } from "@/types";

function ReplyTable({ table }: { table: ChatTable }) {
  return (
    <div className="scroll-slim mt-3 overflow-x-auto">
      <table className="tabular w-full text-sm">
        <thead><tr className="text-subtle">{table.columns.map((c, i) => <th key={c} scope="col" className={cn("pb-1.5 pr-3 font-medium last:pr-0", i ? "text-right" : "text-left")}>{c}</th>)}</tr></thead>
        <tbody>{table.rows.map((row, r) => <tr key={r} className="border-t border-border-strong/60">{row.map((cell, i) => <td key={i} className={cn("py-1.5 pr-3 last:pr-0", i ? "whitespace-nowrap text-right" : "text-left")}>{cell}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

function Message({ message, onRetry }: { message: ChatMessage; onRetry?: () => void }) {
  const mine = message.role === "user";
  return (
    <li className={cn("flex", mine && "justify-end")}>
      <div className={cn("min-w-0 max-w-[92%] break-words rounded-xl px-3.5 py-2.5", mine ? "rounded-br-sm bg-primary-solid text-white" : "rounded-bl-sm bg-raised", message.failed && "border border-critical/50 bg-critical/10")}>
        <span className="sr-only">{mine ? "You: " : "Assistant: "}</span>
        <span className="whitespace-pre-line">{message.text}</span>
        {message.table && <ReplyTable table={message.table} />}
        {message.links && (
          <p className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1">
            {message.links.map((link) => <Link key={link.href} href={link.href} className="rounded-sm font-medium text-primary-text underline-offset-4 hover:underline">{link.label}</Link>)}
          </p>
        )}
        {message.note && <p className="mt-2.5 text-sm text-subtle">{message.note}</p>}
        {message.failed && onRetry && <Button variant="outline" size="sm" className="mt-2.5" onClick={onRetry}><RotateCcw />Try again</Button>}
      </div>
    </li>
  );
}

export function SuggestedQuestions({ className }: { className?: string }) {
  const { send } = useAssistant();
  return (
    <ul className={cn("grid gap-2", className)}>
      {SUGGESTED_QUESTIONS.map((question) => (
        <li key={question}>
          <button type="button" onClick={() => send(question)} className="w-full rounded-lg border px-3.5 py-2.5 text-left transition-colors hover:border-border-strong hover:bg-raised">{question}</button>
        </li>
      ))}
    </ul>
  );
}

export function ChatMessages({ wide }: { wide?: boolean }) {
  const { active, pending, retry } = useAssistant();
  const viewport = useRef<HTMLDivElement>(null);
  const count = active?.messages.length ?? 0;

  useEffect(() => {
    const element = viewport.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [count, pending, active?.id]);

  return (
    <div ref={viewport} className="scroll-slim min-h-0 flex-1 overflow-y-auto px-4 py-4">
      <div className={cn(wide && "mx-auto max-w-3xl")}>
        {active ? (
          <ol aria-live="polite" className="grid gap-3">
            {active.messages.map((message) => <Message key={message.id} message={message} onRetry={retry} />)}
            {pending && (
              <li className="flex w-fit items-center gap-1.5 rounded-xl rounded-bl-sm bg-raised px-4 py-3.5">
                <span className="sr-only">Working on an answer</span>
                {[0, 150, 300].map((delay) => <span key={delay} aria-hidden className="size-1.5 animate-pulse rounded-full bg-muted-foreground" style={{ animationDelay: `${delay}ms` }} />)}
              </li>
            )}
          </ol>
        ) : (
          <div className={cn(wide && "pt-[8dvh]")}>
            <p className={cn("font-semibold", wide ? "text-2xl" : "text-base")}>Ask about your customers</p>
            <p className="mt-1 text-muted-foreground">Answers use the same figures as your dashboard.</p>
            <SuggestedQuestions className={cn("mt-4", wide && "sm:grid-cols-2")} />
          </div>
        )}
      </div>
    </div>
  );
}
