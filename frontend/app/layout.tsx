// Purpose: provide the minimum root layout required by the Next.js App Router scaffold.

import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "FabriX-QA · Fabric Intelligence Workspace",
  description: "ASTM D5430-13 AI fabric defect detection and digital quality grading.",
};

interface RootLayoutProps {
  children: ReactNode;
}

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="en" data-theme="light">
      <body>{children}</body>
    </html>
  );
}
