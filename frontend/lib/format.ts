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

/** An amount in lakhs, in crores once it is large enough to read more easily that way. */
export const formatLakh = (lakh: number) =>
  lakh >= 1000
    ? `Rs ${(lakh / 100).toLocaleString("en-IN", { maximumFractionDigits: 0 })} crore`
    : `Rs ${lakh.toLocaleString("en-IN", { maximumFractionDigits: 2 })} lakh`;
