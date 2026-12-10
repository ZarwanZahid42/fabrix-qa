// Purpose: provide root layout with JWT AuthProvider, WorkspaceProvider, and 3-role RBAC AuthRouteGate.

import type { Metadata } from "next";
import type { ReactNode } from "react";
import { WorkspaceProvider } from "../components/WorkspaceProvider";
import { AuthProvider, AuthRouteGate } from "../lib/auth";
import "./globals.css";

export const metadata: Metadata = {
  title: "FabriX-QA · Fabric Intelligence Workspace",
  description:
    "ASTM D5430-13 AI fabric defect detection, digital roll grading, yield analytics, and loom maintenance portal.",
};

interface RootLayoutProps {
  children: ReactNode;
}

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="en" data-theme="light">
      <body>
        <AuthProvider>
          <WorkspaceProvider>
            <AuthRouteGate>{children}</AuthRouteGate>
          </WorkspaceProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
