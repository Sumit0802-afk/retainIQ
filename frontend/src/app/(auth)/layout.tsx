import type { ReactNode } from "react";
import { AuthCard } from "@/components/auth/auth-card";

/** One card for every page in this folder. It stays in place between them, so its panel can slide across. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <AuthCard />
      {children}
    </>
  );
}
