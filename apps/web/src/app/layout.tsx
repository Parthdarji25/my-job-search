import "./globals.css";

import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { APP_NAME } from "@/lib/config";

import { Providers } from "./providers";

export const metadata: Metadata = {
  title: { default: `${APP_NAME}: track your job search`, template: `%s | ${APP_NAME}` },
  description: "Find jobs, track applications and prepare for interviews. You approve every change AI suggests.",
  icons: { icon: "/favicon.svg" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f6f6f3" },
    { media: "(prefers-color-scheme: dark)", color: "#141513" },
  ],
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
