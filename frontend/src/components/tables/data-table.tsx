"use client";

import { useState, type ReactNode } from "react";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, ChevronsUpDown } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { SortState } from "@/types";

export interface Column<T, K extends string = string> {
  key: K;
  header: string;
  cell: (row: T) => ReactNode;
  /** Makes the column sortable. In controlled mode any value will do. */
  sortValue?: (row: T) => string | number;
  numeric?: boolean;
  /** Where the column goes in the phone layout. The default is a labelled row. */
  mobile?: "title" | "action" | "hidden";
  className?: string;
}

interface DataTableProps<T, K extends string> {
  caption: string;
  columns: Column<T, K>[];
  rows: T[];
  rowKey: (row: T) => string;
  empty: ReactNode;
  /** Provide both to sort on the server. Leave them out to sort in place. */
  sort?: SortState<K>;
  onSortChange?: (sort: SortState<K>) => void;
  initialSort?: SortState<K>;
  /** Tighter rows, and the table layout starts at a narrower width. */
  dense?: boolean;
  /** Extra classes for one row, for example to highlight it. */
  rowClassName?: (row: T) => string | false;
}

/** A table on wide containers, and a list of labelled cards on narrow ones. */
export function DataTable<T, K extends string = string>({ caption, columns, rows, rowKey, empty, sort: controlled, onSortChange, initialSort, dense, rowClassName }: DataTableProps<T, K>) {
  const [local, setLocal] = useState(initialSort);
  const sort = controlled ?? local;
  const sortBy = !controlled && sort ? columns.find((c) => c.key === sort.key)?.sortValue : undefined;
  const sorted = sortBy
    ? [...rows].sort((a, b) => {
        const x = sortBy(a);
        const y = sortBy(b);
        const order = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
        return sort?.direction === "desc" ? -order : order;
      })
    : rows;

  function toggle(column: Column<T, K>) {
    const same = sort?.key === column.key;
    const direction = same ? (sort.direction === "desc" ? "asc" : "desc") : column.numeric ? "desc" : "asc";
    (onSortChange ?? setLocal)({ key: column.key, direction });
  }

  if (!rows.length) return <>{empty}</>;
  const title = columns.find((c) => c.mobile === "title") ?? columns[0];
  const action = columns.find((c) => c.mobile === "action");
  const details = columns.filter((c) => c !== title && c !== action && c.mobile !== "hidden");

  return (
    <div className="@container">
      <div className={cn("scroll-slim relative hidden overflow-x-auto", dense ? "@sm:block" : "@xl:block")}>
        <table className="w-full text-left">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr className="border-b text-sm text-subtle">
              {columns.map((column) => {
                const active = sort?.key === column.key;
                const Icon = !active ? ChevronsUpDown : sort.direction === "asc" ? ArrowUp : ArrowDown;
                return (
                  <th key={column.key} scope="col" aria-sort={active ? (sort.direction === "asc" ? "ascending" : "descending") : undefined} className={cn("whitespace-nowrap px-3 py-2.5 font-medium first:pl-5 last:pr-5", column.numeric && "text-right", column.className)}>
                    {column.sortValue ? (
                      <button type="button" onClick={() => toggle(column)} className={cn("inline-flex items-center gap-1 rounded-sm hover:text-foreground", active && "text-foreground")}>
                        {column.header}
                        <Icon className={cn("size-3.5", !active && "opacity-50")} aria-hidden />
                      </button>
                    ) : column.mobile === "action" ? <span className="sr-only">{column.header}</span> : column.header}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {sorted.map((row) => (
              <tr key={rowKey(row)} className={cn("border-b transition-colors last:border-0 hover:bg-raised/35", rowClassName?.(row))}>
                {columns.map((column) => (
                  <td key={column.key} className={cn("px-3 first:pl-5 last:pr-5", dense ? "py-2" : "py-3", (column.numeric || column.mobile === "action") && "text-right", column.numeric && "tabular", column.className)}>{column.cell(row)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className={cn("divide-y", dense ? "@sm:hidden" : "@xl:hidden")}>
        {sorted.map((row) => (
          <li key={rowKey(row)} className={cn("px-5 py-3.5", rowClassName?.(row))}>
            <div className="flex items-center justify-between gap-3">
              <div className="min-w-0">{title.cell(row)}</div>
              {action && <div className="shrink-0">{action.cell(row)}</div>}
            </div>
            <dl className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-2">
              {details.map((column) => (
                <div key={column.key} className="min-w-0 last:odd:col-span-2">
                  <dt className="text-sm text-subtle">{column.header}</dt>
                  <dd className="tabular min-w-0 break-words">{column.cell(row)}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ul>
    </div>
  );
}

interface PaginationProps {
  page: number;
  pageSize: number;
  total: number;
  noun: string;
  onPageChange: (page: number) => void;
}

export function Pagination({ page, pageSize, total, noun, onPageChange }: PaginationProps) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const first = total ? (page - 1) * pageSize + 1 : 0;
  return (
    <nav aria-label="Pagination" className="flex flex-wrap items-center justify-between gap-3 border-t px-5 py-3">
      <p className="tabular text-sm text-muted-foreground" aria-live="polite">
        {formatNumber(first)} to {formatNumber(Math.min(page * pageSize, total))} of {formatNumber(total)} {noun}
      </p>
      <div className="flex items-center gap-2">
        <Button variant="outline" size="icon-sm" aria-label="Previous page" disabled={page <= 1} onClick={() => onPageChange(page - 1)}><ChevronLeft /></Button>
        <span className="tabular px-1 text-sm">Page {page} of {pages}</span>
        <Button variant="outline" size="icon-sm" aria-label="Next page" disabled={page >= pages} onClick={() => onPageChange(page + 1)}><ChevronRight /></Button>
      </div>
    </nav>
  );
}
