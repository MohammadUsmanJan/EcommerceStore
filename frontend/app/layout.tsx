import "@fontsource-variable/cormorant-garamond";
import "@fontsource-variable/jost";
import "./globals.css";
import type { Metadata } from "next";
import Script from "next/script";
import { StoreProvider } from "@/components/store";
import { getConfig } from "@/lib/server";
import { SITE_URL } from "@/lib/format";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const { store_name } = await getConfig();
  const description = "Handfinished stoles, shawls and ghutras, woven with Indian craft heritage.";
  return {
    metadataBase: new URL(SITE_URL),
    title: { default: `${store_name} — Stoles, Shawls and Ghutras`, template: `%s | ${store_name}` },
    description,
    openGraph: { type: "website", siteName: store_name, description },
    twitter: { card: "summary_large_image" },
    verification: { google: process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION },
  };
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const ga = process.env.NEXT_PUBLIC_GA_ID;
  return (
    <html lang="en-IN">
      <body className="min-h-screen antialiased">
        <StoreProvider>{children}</StoreProvider>
        {ga && /^G-[A-Z0-9]+$/.test(ga) && (
          <>
            <Script src={`https://www.googletagmanager.com/gtag/js?id=${ga}`} />
            <Script id="ga">{`window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','${ga}');`}</Script>
          </>
        )}
      </body>
    </html>
  );
}
