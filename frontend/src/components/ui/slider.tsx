"use client";

import { Slider as Primitive } from "radix-ui";

interface SliderProps {
  label: string;
  hint?: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  format: (value: number) => string;
  onValueChange: (value: number) => void;
}

export function SliderField({ label, hint, value, min, max, step = 1, format, onValueChange }: SliderProps) {
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-sm font-medium">{label}</span>
        <output className="tabular font-semibold">{format(value)}</output>
      </div>
      <Primitive.Root value={[value]} min={min} max={max} step={step} onValueChange={([next]) => onValueChange(next)} className="relative mt-1 flex h-6 touch-none select-none items-center">
        <Primitive.Track className="relative h-1.5 grow rounded-full bg-raised">
          <Primitive.Range className="absolute h-full rounded-full bg-primary" />
        </Primitive.Track>
        <Primitive.Thumb aria-label={label} aria-valuetext={format(value)} className="block size-4.5 cursor-grab rounded-full border-2 border-primary bg-foreground transition-shadow hover:shadow-[0_0_0_5px_var(--primary-soft)] active:cursor-grabbing" />
      </Primitive.Root>
      {hint && <p className="text-sm text-subtle">{hint}</p>}
    </div>
  );
}
