import type { AssistantReply, ChatMessage } from "@/types";
import { answer } from "@/mocks/assistant";
import { request } from "./client";

/** The latest messages of the chat, so follow-up questions make sense. Tables are sent as text. */
const toHistory = (messages: ChatMessage[]) =>
  messages
    .filter((m) => !m.failed && m.text)
    .slice(-10)
    .map((m) => ({ role: m.role, text: [m.text, ...(m.table?.rows.map((row) => row.join(", ")) ?? [])].join("\n").slice(0, 4000) }));

export const askAssistant = (question: string, earlier: ChatMessage[]) =>
  request<AssistantReply>({ path: "/assistant/messages", method: "POST", body: { question, history: toHistory(earlier) }, mock: () => answer(question), delay: 900 });

export const SUGGESTED_QUESTIONS = [
  "Why are customers leaving?",
  "Show top high-risk customers",
  "What's our LTV forecast?",
  "Create a retention campaign",
];
