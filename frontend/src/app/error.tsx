"use client";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/states";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return <Card role="alert"><EmptyState title="This page stopped working" description="Reload it to carry on. Anything you saved is still there." action={<Button onClick={reset}>Reload page</Button>} /></Card>;
}
