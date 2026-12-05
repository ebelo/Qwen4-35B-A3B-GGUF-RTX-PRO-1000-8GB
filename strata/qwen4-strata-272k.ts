import { spawn, type ChildProcess } from "node:child_process";
import { homedir } from "node:os";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const healthUrl = "http://127.0.0.1:18100/health";

async function ready() {
  try {
    return (await fetch(healthUrl, { signal: AbortSignal.timeout(1000) })).ok;
  } catch {
    return false;
  }
}

export default function (pi: ExtensionAPI) {
  let relay: ChildProcess | undefined;
  let starting: Promise<void> | undefined;

  async function startRelay() {
    if (!relay) {
      const child = spawn("python3", [
        join(homedir(), ".local/bin/qwen4-strata-272k-bridge.py"), "--serve",
      ], { stdio: "ignore" });
      relay = child;
      const clear = () => { if (relay === child) relay = undefined; };
      child.once("error", clear);
      child.once("exit", clear);
    }
    for (let attempt = 0; attempt < 12; attempt++) {
      if (await ready()) return;
      await delay(150);
    }
    throw new Error("Qwen 4 is unavailable. Start the Windows server with Start-Strata.ps1 -Profile Pi272K.");
  }

  pi.on("before_provider_request", async (_event, ctx) => {
    if (ctx.model?.provider !== "qwen4-strata-272k" || ctx.model.id !== "qwen4-local") return;
    if (await ready()) return;
    starting ??= startRelay().finally(() => { starting = undefined; });
    await starting;
  });

  pi.on("session_shutdown", () => { relay?.kill(); });
}
