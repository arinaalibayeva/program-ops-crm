"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";

/** Type the short code shown at an event to open its check-in. */
export default function CheckinCodePage() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      const { token } = await api<{ token: string }>(`/checkin/code/${encodeURIComponent(code.trim())}`);
      router.push(`/checkin/${token}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col px-4 py-10 sm:py-16">
      <h1 className="text-3xl font-bold tracking-tight">Check In</h1>
      <form onSubmit={submit} className="mt-6 space-y-3">
        <div className="space-y-1.5">
          <Label htmlFor="code">Event code</Label>
          <Input
            id="code"
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            placeholder="e.g. K7MP2Q"
            autoCapitalize="characters"
            autoComplete="off"
            maxLength={12}
            className="font-mono tracking-widest"
            autoFocus
          />
        </div>
        {error && <p className="text-sm text-bad-ink">{error}</p>}
        <Button type="submit" className="w-full" disabled={busy || code.trim().length < 4}>
          Continue
        </Button>
      </form>
    </main>
  );
}
