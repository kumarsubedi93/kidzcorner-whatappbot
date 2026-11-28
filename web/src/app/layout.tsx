import type { Metadata } from "next";
import { DM_Mono, Instrument_Sans, Schibsted_Grotesk } from "next/font/google";
import "./globals.css";
import { ToastProvider } from "@/components/toast";

const display = Schibsted_Grotesk({ variable: "--ff-display", subsets: ["latin"], weight: ["700"] });
const body = Instrument_Sans({ variable: "--ff-body", subsets: ["latin"], weight: ["400", "500", "600"] });
const mono = DM_Mono({ variable: "--ff-mono", subsets: ["latin"], weight: ["400", "500"] });

export const metadata: Metadata = {
  title: "School WhatsApp Assistant",
  description: "Answers parents on WhatsApp from each school's approved FAQs, and hands the rest to staff.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} ${mono.variable}`}>
      <body className="font-sans antialiased">
        <ToastProvider>{children}</ToastProvider>
      </body>
    </html>
  );
}
