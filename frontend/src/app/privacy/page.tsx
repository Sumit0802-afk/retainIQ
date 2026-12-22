import type { Metadata } from "next";
import { LegalPage } from "@/components/auth/legal-page";

export const metadata: Metadata = { title: "Privacy" };

export default function Page() {
  return (
    <LegalPage title="Privacy Policy" updated="22 December 2026" sections={[
      { heading: "What is stored about you", text: "Your name, username, email, mobile number, and a scrambled form of your password that can't be turned back. For each sign-in: the time, browser, system and IP address." },
      { heading: "Why", text: "To sign you in, to send you codes and security alerts, and to show you where your account is used." },
      { heading: "Cookies", text: "One cookie keeps you signed in. If you continue with Google or GitHub, a second one lasts up to 10 minutes. There are no advertising or tracking cookies." },
      { heading: "Who else sees data", text: "Codes and alerts go through the email or text message provider. Questions to the AI Assistant, with the customer names and figures needed to answer them, go to Google Gemini. Data is not sold." },
      { heading: "Separate companies", text: "Every company has its own workspace. Its users see only that company's customers." },
      { heading: "Deleting your data", text: "Ask the person who runs RetainIQ to delete your account. Your sign-in history and sessions are deleted with it." },
    ]} />
  );
}
