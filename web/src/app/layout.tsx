import type { Metadata, Viewport } from "next";
import { Barlow_Semi_Condensed, Inter } from "next/font/google";
import { COLORS } from "@/lib/ui/colors";
import { LESSON_ROWS } from "@/lib/allLessons";
import { siteUrl } from "@/lib/siteUrl";
import "./globals.css";

// Inter is the font of Blender's own interface. globals.css makes these `font-sans` and `font-display`.
const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });
const barlow = Barlow_Semi_Condensed({ variable: "--font-barlow", subsets: ["latin"], weight: "600" });

export const metadata: Metadata = {
  title: { default: "Blearn: learn Blender by building", template: "%s | Blearn" },
  description: `${LESSON_ROWS.length} Blender lessons with a 3D model you can click, and an extension that checks your work inside Blender.`,
  applicationName: "Blearn",
  metadataBase: new URL(siteUrl()),
  // Next fills in the title and the description of each page.
  openGraph: { siteName: "Blearn", type: "website" },
};

export const viewport: Viewport = {
  themeColor: COLORS.head,
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${inter.variable} ${barlow.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
