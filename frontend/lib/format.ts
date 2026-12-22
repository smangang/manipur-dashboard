const FORMAT = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "Asia/Kolkata",
});

/** Formats an ISO date or timestamp as a date in India. */
export const formatDate = (value: string) => FORMAT.format(new Date(value));

export const formatNumber = (value: number) => value.toLocaleString("en-IN");

export const count = (n: number, noun: string) => `${formatNumber(n)} ${noun}${n === 1 ? "" : "s"}`;
