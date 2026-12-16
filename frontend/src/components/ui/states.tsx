import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { Resource } from "@/hooks/use-resource";
import { cn } from "@/lib/utils";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-xl bg-card", className)} />;
}

interface EmptyStateProps {
  icon?: LucideIcon;
  title: string;
  description: string;
  action?: ReactNode;
}

export function EmptyState({ icon: Icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      {Icon && <Icon className="mb-3 size-6 text-subtle" aria-hidden />}
      <p className="font-semibold">{title}</p>
      <p className="mt-1 max-w-sm text-muted-foreground">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

const PageSkeleton = () => (
  <div className="grid gap-4" aria-hidden>
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-32" />)}
    </div>
    <Skeleton className="h-80" />
    <Skeleton className="h-64" />
  </div>
);

interface AsyncProps<T> {
  resource: Resource<T>;
  skeleton?: ReactNode;
  children: (data: T) => ReactNode;
}

/** Renders the loading, error and ready states of a resource. */
export function Async<T>({ resource, skeleton = <PageSkeleton />, children }: AsyncProps<T>) {
  if (resource.error) {
    return (
      <Card role="alert">
        <EmptyState title="This data didn't load" description={`${resource.error.message} Check that the API is running, then try again.`} action={<Button variant="outline" onClick={resource.refresh}>Try again</Button>} />
      </Card>
    );
  }
  if (resource.data === undefined) return <div aria-busy="true"><span className="sr-only">Loading</span>{skeleton}</div>;
  return <div className={cn("transition-opacity", resource.refreshing && "opacity-60")} aria-busy={resource.refreshing}>{children(resource.data)}</div>;
}
