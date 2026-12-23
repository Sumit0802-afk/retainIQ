import type { Customer, CustomerQuery, CustomerSortKey, Paginated } from "@/types";
import { customers } from "@/mocks/customers";
import { segmentMembers } from "@/mocks/metrics";
import { request, toQuery } from "./client";

const DEFAULT_SORT = { key: "churnProbability", direction: "desc" } as const;

function compare(a: Customer, b: Customer, key: CustomerSortKey) {
  if (key === "churnProbability") {
    // Cancelled customers have no current risk, so they sort below everyone else.
    const risk = (c: Customer) => (c.cancelledDate ? -1 : c.churnProbability);
    return risk(a) - risk(b);
  }
  const x = a[key];
  const y = b[key];
  return typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
}

function search(query: CustomerQuery): Paginated<Customer> {
  const { pageSize = 10, sort = DEFAULT_SORT } = query;
  const term = query.search?.trim().toLowerCase();
  const source = query.segment && query.segment !== "all" ? segmentMembers(query.segment) : customers;
  const rows = source.filter(
    (c) =>
      (!term || `${c.name} ${c.company} ${c.email} ${c.id}`.toLowerCase().includes(term)) &&
      (!query.plan || query.plan === "all" || c.plan === query.plan) &&
      (!query.status || query.status === "all" || (query.status === "current" ? !c.cancelledDate : c.status === query.status)) &&
      (!query.risk || query.risk === "all" || (!c.cancelledDate && c.riskBand === query.risk)),
  );
  const direction = sort.direction === "asc" ? 1 : -1;
  rows.sort((a, b) => compare(a, b, sort.key) * direction || a.id.localeCompare(b.id));
  // A page past the end shows the last page.
  const page = Math.min(query.page ?? 1, Math.max(1, Math.ceil(rows.length / pageSize)));
  return { rows: rows.slice((page - 1) * pageSize, page * pageSize), total: rows.length, page, pageSize };
}

export function getCustomers(query: CustomerQuery) {
  const { sort, pageSize, ...filters } = query;
  return request<Paginated<Customer>>({
    path: `/customers${toQuery({ ...filters, page_size: pageSize, sort: sort?.key, direction: sort?.direction })}`,
    mock: () => search(query),
  });
}

export function getCustomer(id: string) {
  return request<Customer | null>({
    path: `/customers/${encodeURIComponent(id)}`,
    mock: () => customers.find((c) => c.id === id) ?? null,
    nullIfMissing: true,
  });
}
