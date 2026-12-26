import { BackendStatus } from "@/components/backend-status";

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-10 px-6">
      <div className="max-w-md text-center">
        <h1 className="text-4xl font-semibold tracking-tight">BotStation</h1>
        <p className="mt-3 text-base text-foreground/70">
          Host, manage and monitor your Telegram bots from one dashboard.
        </p>
      </div>
      <BackendStatus />
    </main>
  );
}