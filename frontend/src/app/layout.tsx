import type { Metadata, Viewport } from "next";
import "@fontsource-variable/anek-latin/wght.css";
import "./globals.css";
import { AppShell } from "@/components/layout/app-shell";

export const metadata: Metadata = {
  title: { default: "RetainIQ", template: "%s | RetainIQ" },
  description: "Customer intelligence and retention for SaaS businesses.",
};

export const viewport: Viewport = {
  themeColor: "#1c202a",
  // The page shrinks when a phone's keyboard opens, so the keyboard doesn't cover the chat box or a dialog's buttons.
  interactiveWidget: "resizes-content",
};

// Runs before first paint so a saved theme never flashes.
const applyTheme = `try{var t=JSON.parse(localStorage.getItem("retainiq:theme"));if(t==="midnight"||t==="light")document.documentElement.dataset.theme=t}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" data-theme="slate" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: applyTheme }} />
      </head>
      <body>
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
