export default function Home() {
  return (
    <main className="flex flex-1 items-center justify-center px-6">
      <div className="max-w-md text-center">
        <h1 className="text-4xl font-semibold tracking-tight">BotStation</h1>
        <p className="mt-3 text-base text-foreground/70">
          Host, manage and monitor your Telegram bots from one dashboard.
        </p>
        <p className="mt-8 inline-block rounded-full border border-foreground/15 px-4 py-1.5 text-sm text-foreground/70">
          Frontend is running
        </p>
      </div>
    </main>
  );
}