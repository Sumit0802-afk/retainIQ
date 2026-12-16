import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/states";

export default function NotFound() {
  return <Card><EmptyState title="Page not found" description="The link may be wrong, or the page may have moved." action={<Button asChild><Link href="/dashboard">Go to dashboard</Link></Button>} /></Card>;
}
