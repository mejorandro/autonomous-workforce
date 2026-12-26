import type { Metadata } from "next";
import type { ReactNode } from "react";

import "@fontsource/barlow/latin-400.css";
import "@fontsource/barlow/latin-500.css";
import "@fontsource/barlow-semi-condensed/latin-500.css";
import "@fontsource/barlow-semi-condensed/latin-700.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "Developer workspace",
  description: "Follow and review the work of the Developer Agent.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
