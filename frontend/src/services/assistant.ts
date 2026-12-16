import type { AssistantReply } from "@/types";
import { answer } from "@/mocks/assistant";
import { request } from "./client";

export const askAssistant = (question: string) =>
  request<AssistantReply>({ path: "/assistant/messages", method: "POST", body: { question }, mock: () => answer(question), delay: 900 });

export const SUGGESTED_QUESTIONS = [
  "Why are customers churning?",
  "Show top high-risk customers",
  "What's our LTV forecast?",
  "Create a retention campaign",
];
