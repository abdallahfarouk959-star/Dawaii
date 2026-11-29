import { RotateCcw } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { ChatPanel } from "../components/ChatPanel.tsx";
import { useChat } from "../context/ChatContext.tsx";

export default function ChatPage() {
  const { messages, handleNewChat } = useChat();

  return (
    <div className="flex min-h-screen flex-col bg-base text-pine" dir="rtl">
      <Navbar />

      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col px-6 py-8 sm:py-10">
        {/* Header */}
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p
              className="font-english text-xs font-medium tracking-[0.16em] text-forest"
              dir="ltr"
            >
              DAWAI ASSISTANT
            </p>
            <h1 className="mt-2 text-2xl font-bold text-pine sm:text-3xl">
              اسأل دوائي
            </h1>
            <p className="mt-2 text-sm leading-7 text-pine/85">
              اسأل عن سعر الدواء أو بدائله أو معلومات عن دواء محدد.
            </p>
          </div>

          {messages.length > 0 && (
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1.5 rounded-lg border border-forest/60 bg-base px-3.5 py-2 text-xs font-bold text-pine transition-colors hover:bg-pine hover:text-base"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              محادثة جديدة
            </button>
          )}
        </div>

        <div className="mt-6 flex flex-1 flex-col min-h-0">
          <ChatPanel />
        </div>
      </main>
    </div>
  );
}
