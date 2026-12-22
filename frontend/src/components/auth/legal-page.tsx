import Link from "next/link";
import { LogoMark } from "@/components/sidebar/logo";

export function LegalPage({ title, updated, sections }: { title: string; updated: string; sections: { heading: string; text: string }[] }) {
  return (
    <main className="mx-auto max-w-2xl px-5 py-12">
      <Link href="/signup" className="inline-flex items-center gap-2 text-lg font-bold"><LogoMark className="size-8" />RetainIQ</Link>
      <h1 className="mt-8 text-3xl font-bold tracking-[-0.02em]">{title}</h1>
      <p className="mt-1 text-subtle">Last changed {updated}</p>
      {sections.map((s) => (
        <section key={s.heading} className="mt-7">
          <h2 className="text-lg font-semibold">{s.heading}</h2>
          <p className="mt-1 leading-relaxed text-muted-foreground">{s.text}</p>
        </section>
      ))}
    </main>
  );
}
