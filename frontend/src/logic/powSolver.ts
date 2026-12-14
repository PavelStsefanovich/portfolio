import { buildPowInput, sha256Hex } from "./powHash";
import type { PowChallengePayload } from "./powWorker";

export interface PowSolutionPayload extends PowChallengePayload {
  nonce: number;
}

async function solveInline(
  challenge: PowChallengePayload,
  signal?: AbortSignal
): Promise<PowSolutionPayload> {
  const prefix = "0".repeat(challenge.difficulty);
  let nonce = 0;

  while (true) {
    if (signal?.aborted) {
      throw new DOMException("Proof-of-Work cancelled", "AbortError");
    }
    const hash = await sha256Hex(
      buildPowInput(
        challenge.salt,
        challenge.issued_at,
        challenge.expires_at,
        challenge.difficulty,
        nonce
      )
    );
    if (hash.startsWith(prefix)) {
      return { ...challenge, nonce };
    }
    nonce += 1;
    if (nonce % 1000 === 0) {
      await new Promise((resolve) => setTimeout(resolve, 0));
    }
  }
}

/**
 * Solve a stateless SHA-256 Proof-of-Work challenge in a Web Worker (with inline fallback).
 */
export function solvePowChallenge(
  challenge: PowChallengePayload,
  signal?: AbortSignal
): Promise<PowSolutionPayload> {
  if (typeof Worker === "undefined") {
    return solveInline(challenge, signal);
  }

  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL("./powWorker.ts", import.meta.url), {
      type: "module",
    });

    const cleanup = () => {
      signal?.removeEventListener("abort", onAbort);
      worker.terminate();
    };

    const onAbort = () => {
      cleanup();
      reject(new DOMException("Proof-of-Work cancelled", "AbortError"));
    };

    if (signal?.aborted) {
      onAbort();
      return;
    }

    signal?.addEventListener("abort", onAbort, { once: true });

    worker.onmessage = (event: MessageEvent<{ nonce: number }>) => {
      cleanup();
      resolve({ ...challenge, nonce: event.data.nonce });
    };

    worker.onerror = () => {
      cleanup();
      solveInline(challenge, signal).then(resolve, reject);
    };

    worker.postMessage(challenge);
  });
}
