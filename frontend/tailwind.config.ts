import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.tsx", "./components/**/*.tsx", "./lib/**/*.ts"],
  theme: {
    extend: {
      colors: {
        ink: "#16302b",
        moss: "#1f5c4d",
        reed: "#e9f0ea",
        marigold: "#f2b441",
      },
    },
  },
};

export default config;
