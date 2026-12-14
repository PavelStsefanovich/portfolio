import { buildPowInput, sha256Hex } from "./powHash";

export interface PowChallengePayload {
  salt: string;
  issued_at: number;
  expires_at: number;
  difficulty: number;
  signature: string;
}

self.onmessage = async (event: MessageEvent<PowChallengePayload>) => {
  const challenge = event.data;
  const prefix = "0".repeat(challenge.difficulty);
  let nonce = 0;
  while (true) {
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
      self.postMessage({ nonce });
      return;
    }
    nonce += 1;
  }
};
