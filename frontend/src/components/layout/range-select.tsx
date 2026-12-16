"use client";

import { CalendarDays } from "lucide-react";
import { Select } from "@/components/ui/select";
import { RANGE_LABELS } from "@/lib/labels";
import type { DateRange } from "@/types";

const options = (Object.keys(RANGE_LABELS) as DateRange[]).map((value) => ({ value, label: RANGE_LABELS[value] }));

export function RangeSelect({ value, onValueChange }: { value: DateRange; onValueChange: (value: DateRange) => void }) {
  return <Select aria-label="Date range" icon={CalendarDays} value={value} onValueChange={onValueChange} options={options} className="w-44" />;
}
