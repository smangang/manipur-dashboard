export const SITE_NAME = "Manipur Public Awareness Portal";

export const DEFAULT_DISCLAIMER =
  "This portal is not affiliated with the Government of Manipur. Data is compiled from publicly available official sources. Verify with the original source before acting.";

export const MODULES = [
  {
    href: "/schemes",
    title: "Schemes",
    description: "Government schemes: who can apply, what they offer and where to apply.",
  },
  {
    href: "/jobs",
    title: "Jobs",
    description: "Public job notices, with closing dates and links to the official notification.",
  },
  {
    href: "/mgnrega",
    title: "MGNREGA",
    description: "Rural employment spending and works, by district, block and village.",
  },
  {
    href: "/projects",
    title: "Projects",
    description: "Major development projects: cost, funds used and progress.",
  },
] as const;

export const NAV = [
  { href: "/", title: "Home" },
  ...MODULES.map(({ href, title }) => ({ href, title })),
  { href: "/sources", title: "Sources" },
];

export const LEVELS: Record<string, string> = {
  state: "State scheme",
  central: "Central scheme",
  both: "State and central scheme",
};
