import Link from "next/link";
import { Avatar } from "@/components/customers/avatar";
import type { Customer } from "@/types";

export function CustomerCell({ customer }: { customer: Customer }) {
  return (
    <Link href={`/customers/${customer.id}`} className="group flex min-w-0 items-center gap-3 rounded-md">
      <Avatar name={customer.name} />
      <span className="min-w-0">
        <span className="block truncate font-medium leading-snug underline-offset-4 group-hover:underline">{customer.name}</span>
        <span className="block truncate text-sm text-subtle">{customer.company}</span>
      </span>
    </Link>
  );
}
