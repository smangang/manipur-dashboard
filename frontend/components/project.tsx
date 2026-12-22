import type { Project } from "@/lib/api";
import { formatLakh, formatNumber } from "@/lib/format";

export const STATUS: Record<string, string> = {
  "In-Progress": "In progress",
  Completed: "Completed",
};

/** A doubtful amount is shown exactly as published, never converted. */
export function Amount({ value, project }: { value: number | null; project: Project }) {
  if (value === null) return <>Not published</>;
  if (project.amounts_doubtful) return <>{formatNumber(value)} lakh, as published (in doubt)</>;
  return <>{formatLakh(value)}</>;
}
