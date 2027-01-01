import type { Metadata } from "next";

import Backdrop from "@/components/Backdrop";
import Sidebar from "@/components/Sidebar";
import TopBar from "@/components/TopBar";
import { AuthGate, AuthProvider } from "@/lib/auth";
import { UiProvider } from "@/lib/ui";

import "../styles/globals.css";

export const metadata: Metadata = {
  title: "CiteMate",
  description: "Ask about your documents, understand them and remember them",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-surface text-on-surface overflow-hidden">
        <UiProvider>
          <AuthProvider>
            <div className="flex h-screen w-full overflow-hidden">
              <Sidebar />
              <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
                <TopBar />
                <div className="relative min-h-0 flex-1">
                  <Backdrop />
                  <main className="relative h-full overflow-y-auto">
                    <AuthGate>{children}</AuthGate>
                  </main>
                </div>
              </div>
            </div>
          </AuthProvider>
        </UiProvider>
      </body>
    </html>
  );
}
