import "./globals.css";
import type { Metadata } from "next";
import { Nav } from "@/components/nav";

export const metadata: Metadata = {
  title: "Personal AI Career Agent",
  description: "Local AI career assistant — resume, jobs, tailoring, tracker, interview prep.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="min-h-screen flex">
          <Nav />
          <main className="flex-1 p-6 md:p-8 max-w-6xl">{children}</main>
        </div>
      </body>
    </html>
  );
}
