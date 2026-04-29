import "@/styles/globals.css";
import type { Metadata } from "next";
import { DM_Sans } from "next/font/google";
import { Toaster } from "react-hot-toast";
import { ReactQueryProvider } from "@/lib/query-provider";
import { AuthHydrator } from "@/components/auth/AuthHydrator";


const dmSans = DM_Sans({
  subsets: ["latin"],
  variable: "--font-body",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    template: "%s | Proagromark",
    default: "Proagromark — Farm to Table Marketplace",
  },
  description:
    "Zimbabwe's premier agricultural marketplace. Buy fresh produce directly from local farmers with guaranteed quality and delivery.",
  keywords: ["agriculture", "marketplace", "Zimbabwe", "farmers", "fresh produce"],
  openGraph: {
    type: "website",
    locale: "en_ZW",
    siteName: "Proagromark",
  },
  robots: {
    index: true,
    follow: true,
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        {/* Clash Display for headings */}
        <link
          href="https://api.fontshare.com/v2/css?f[]=clash-display@400,500,600,700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className={`${dmSans.variable} font-body antialiased bg-neutral-50`}>
        <ReactQueryProvider>
          <AuthHydrator />
          {children}
          <Toaster
            position="top-right"
            toastOptions={{
              duration: 4000,
              style: {
                background: "#262626",
                color: "#fafafa",
                borderRadius: "12px",
                fontSize: "14px",
                fontFamily: "var(--font-body)",
              },
              success: {
                iconTheme: { primary: "#22c55e", secondary: "#fafafa" },
              },
              error: {
                iconTheme: { primary: "#ef4444", secondary: "#fafafa" },
              },
            }}
          />
        </ReactQueryProvider>
      </body>
    </html>
  );
}
