"use client";

import { createContext, useContext, useMemo, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { ChatPanel } from "@/components/assistant/chat-panel";
import { Dialog } from "@/components/ui/dialog";
import { useStore } from "@/lib/persistent-store";
import { chatStore } from "@/lib/stores";
import { createId } from "@/lib/utils";
import { askAssistant } from "@/services/assistant";
import type { ChatMessage, Conversation } from "@/types";

interface AssistantContextValue {
  conversations: Conversation[];
  active: Conversation | undefined;
  /** True while the open conversation waits for a reply. */
  pending: boolean;
  open: boolean;
  setOpen: (open: boolean) => void;
  send: (text: string) => void;
  retry: () => void;
  select: (id: string | null) => void;
  remove: (id: string) => void;
}

const AssistantContext = createContext<AssistantContextValue | null>(null);

export function useAssistant() {
  const value = useContext(AssistantContext);
  if (!value) throw new Error("useAssistant must be used inside AssistantProvider.");
  return value;
}

function updateConversation(id: string, change: (messages: ChatMessage[]) => ChatMessage[]) {
  chatStore.set((state) => ({
    ...state,
    conversations: state.conversations.map((c) => (c.id === id ? { ...c, messages: change(c.messages), updatedAt: Date.now() } : c)),
  }));
}

/** One conversation state shared by the dashboard panel, the side sheet and the full page. */
export function AssistantProvider({ children }: { children: ReactNode }) {
  const { conversations, activeId } = useStore(chatStore);
  const [pendingIds, setPendingIds] = useState<string[]>([]);
  const [openOn, setOpenOn] = useState<string | null>(null);
  const pathname = usePathname();

  const value = useMemo<AssistantContextValue>(() => {
    const active = conversations.find((c) => c.id === activeId);

    async function ask(id: string, question: string, earlier: ChatMessage[]) {
      setPendingIds((ids) => [...ids, id]);
      let reply: ChatMessage;
      try {
        reply = { ...(await askAssistant(question, earlier)), id: createId("msg"), role: "assistant", at: Date.now() };
      } catch {
        reply = { id: createId("msg"), role: "assistant", text: "That answer didn't load. Check your connection and try again.", failed: true, at: Date.now() };
      }
      updateConversation(id, (messages) => [...messages, reply]);
      setPendingIds((ids) => ids.filter((x) => x !== id));
    }

    return {
      conversations,
      active,
      pending: active ? pendingIds.includes(active.id) : false,
      // The sheet belongs to the page it was opened on, so following a link closes it.
      open: openOn === pathname,
      setOpen: (next) => setOpenOn(next ? pathname : null),
      send(text) {
        const question = text.trim();
        if (!question || (active && pendingIds.includes(active.id))) return;
        const message: ChatMessage = { id: createId("msg"), role: "user", text: question, at: Date.now() };
        const id = active?.id ?? createId("chat");
        if (active) updateConversation(id, (messages) => [...messages, message]);
        else chatStore.set((state) => ({ activeId: id, conversations: [{ id, title: question.slice(0, 60), messages: [message], updatedAt: Date.now() }, ...state.conversations].slice(0, 30) }));
        void ask(id, question, active?.messages ?? []);
      },
      retry() {
        const question = active?.messages.findLast((m) => m.role === "user");
        if (!active || !question) return;
        updateConversation(active.id, (messages) => messages.filter((m) => !m.failed));
        void ask(active.id, question.text, active.messages.slice(0, active.messages.indexOf(question)));
      },
      select: (id) => chatStore.set((state) => ({ ...state, activeId: id })),
      remove: (id) => chatStore.set((state) => ({ activeId: state.activeId === id ? null : state.activeId, conversations: state.conversations.filter((c) => c.id !== id) })),
    };
  }, [conversations, activeId, pendingIds, openOn, pathname]);

  return (
    <AssistantContext value={value}>
      {children}
      <Dialog open={value.open} onOpenChange={value.setOpen} title="AI Assistant" kind="sheet-right" hideHeader>
        <ChatPanel onClose={() => value.setOpen(false)} />
      </Dialog>
    </AssistantContext>
  );
}
