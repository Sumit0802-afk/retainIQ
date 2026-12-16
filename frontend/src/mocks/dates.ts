export const DAY = 86_400_000;
/** The sample dataset ends on this date, so figures never drift. */
export const AS_OF = Date.UTC(2026, 11, 15);
export const toIso = (time: number) => new Date(time).toISOString().slice(0, 10);
export const fromIso = (iso: string) => Date.parse(`${iso}T00:00:00Z`);
