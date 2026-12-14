import { APP_CONFIG } from "../config/env";
import { CONTACT_TOPICS, type ContactTopicId } from "../data/siteContent";
import type { PowChallengePayload } from "./powWorker";
import type { PowSolutionPayload } from "./powSolver";

export interface ContactFormDraft {
  name: string;
  email: string;
  topic: ContactTopicId;
  company: string;
  message: string;
  website_url: string;
}

export interface ContactSubmissionRequest extends ContactFormDraft {
  pow: PowSolutionPayload;
}

export interface ContactSubmissionResult {
  status: "sent";
  message: string;
}

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function topicRequiresCompany(topic: ContactTopicId): boolean {
  const found = CONTACT_TOPICS.find((t) => t.id === topic);
  return Boolean(found?.requiresCompany);
}

export function validateContactDraft(draft: ContactFormDraft): string | null {
  const name = draft.name.trim();
  const email = draft.email.trim();
  const company = draft.company.trim();
  const message = draft.message.trim();

  if (name.length < 2) {
    return "Please enter your name (at least 2 characters).";
  }
  if (!EMAIL_REGEX.test(email)) {
    return "Please enter a valid email address so I can reply.";
  }
  if (topicRequiresCompany(draft.topic) && !company) {
    return "Please include your company or organization for recruiting/consulting inquiries.";
  }
  if (message.length < 20) {
    return "Please share a bit more context (at least 20 characters).";
  }
  if (message.length > 3000) {
    return "Message is too long (maximum 3,000 characters).";
  }
  return null;
}

export async function fetchContactChallenge(
  signal?: AbortSignal
): Promise<PowChallengePayload> {
  const response = await fetch(`${APP_CONFIG.apiBaseUrl}/contact/challenge`, {
    method: "GET",
    headers: { Accept: "application/json" },
    cache: "no-store",
    signal,
  });
  if (!response.ok) {
    throw new Error("Unable to initialize contact verification. Please try again.");
  }
  return (await response.json()) as PowChallengePayload;
}

export async function submitContactForm(
  payload: ContactSubmissionRequest,
  signal?: AbortSignal
): Promise<ContactSubmissionResult> {
  const response = await fetch(`${APP_CONFIG.apiBaseUrl}/contact`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(payload),
    signal,
  });

  const data = (await response.json().catch(() => ({}))) as {
    detail?: string | Array<{ msg?: string }>;
    status?: string;
    message?: string;
  };

  if (!response.ok) {
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      throw new Error(data.detail[0]?.msg || "Please check your form details and try again.");
    }
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Unable to send your message right now. Please try again."
    );
  }

  return {
    status: "sent",
    message: data.message || "Thanks for reaching out! Your message has been delivered.",
  };
}
