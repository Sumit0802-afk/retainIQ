import type { Metadata } from "next";
import { LegalPage } from "@/components/auth/legal-page";

export const metadata: Metadata = { title: "Terms" };

export default function Page() {
  return (
    <LegalPage title="Terms & Conditions" updated="22 December 2026" sections={[
      { heading: "What RetainIQ is", text: "RetainIQ is a learning project. It shows which customers may stop paying, and why. It comes without any guarantee, and it may change or stop at any time." },
      { heading: "Your account", text: "Use your own email, keep your password private, and tell the person who runs RetainIQ if someone else gets into your account." },
      { heading: "Your data", text: "Only add customer data that you are allowed to use. It stays yours. Don't add real customer data while RetainIQ is still a demo." },
      { heading: "Scores are estimates", text: "Leaving risk and LTV figures are predictions, not facts. Don't use them as the only reason for a decision about a person." },
      { heading: "Fair use", text: "Don't try to get into other companies' workspaces, overload the service or use it to break the law. Accounts that do can be closed." },
    ]} />
  );
}
