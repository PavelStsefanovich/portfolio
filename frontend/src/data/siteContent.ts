/** Pure structured content for the Interactive Bento Hub (decoupled from UI). */

export type ContactTopicId = "recruiting" | "consulting" | "open_source" | "general";

export interface CraftItem {
  tag: string;
  tone: "sky" | "indigo" | "emerald" | "amber";
  summary: string;
}

export interface RepoShowcaseItem {
  id: string;
  name: string;
  language: string;
  description: string;
  url: string;
  icon: "layers" | "shield" | "terminal" | "zap";
  highlights: string[];
}

export interface ArchitectureLayer {
  id: string;
  label: string;
  route: string;
  detail: string;
  costNote: string;
}

export interface ContactTopicOption {
  id: ContactTopicId;
  label: string;
  requiresCompany: boolean;
}

export interface ProfileConfig {
  name: string;
  domain: string;
  city: string;
  location: string;
  roleLine: string;
  bio: string;
  experienceTagline: string;
  githubUrl: string;
  linkedinUrl: string;
}

export const PROFILE: ProfileConfig = {
  name: "Pavel Stsefanovich",
  domain: "pavel.stsefanovich.com",
  city: "Austin, TX",
  location: "Austin, TX · Hybrid & Remote (US)",
  roleLine: "Cloud, DevSecOps & AI Platform Engineer",
  bio: "I build calm, self-healing cloud foundations across AWS Commercial & GovCloud, automated FedRAMP/NIST security pipelines, and Bedrock agentic and MCP developer platforms that help teams ship faster.",
  experienceTagline: "13+ yrs shipping resilient systems",
  githubUrl: "https://github.com/PavelStsefanovich",
  linkedinUrl: "https://www.linkedin.com/in/pavel-stsefanovich",
};

export const CRAFT_ITEMS: readonly CraftItem[] = [
  {
    tag: "AI",
    tone: "sky",
    summary: "Amazon Bedrock (Claude), MCP servers & Agentic SDLC",
  },
  {
    tag: "IaC",
    tone: "indigo",
    summary: "OpenTofu, Terragrunt & Pulumi (Python)",
  },
  {
    tag: "Sec",
    tone: "emerald",
    summary: "AWS GovCloud, FedRAMP, NIST 800-53 & FIPS 140",
  },
  {
    tag: "Ops",
    tone: "amber",
    summary: "Amazon EKS (Istio), ECS & ARM64 Serverless",
  },
];

export const REPO_SHOWCASE: readonly RepoShowcaseItem[] = [
  {
    id: "portfolio",
    name: "portfolio",
    language: "Python / TypeScript",
    description:
      "This site's full source and Pulumi Python 3.13 stack: edge-cached React Bento Hub + ARM64 serverless contact & Field Notes API with self-hosted SHA-256 Proof-of-Work.",
    url: "https://github.com/PavelStsefanovich/portfolio",
    icon: "zap",
    highlights: ["CloudFront OAC", "ARM64 Lambda", "Self-Hosted PoW"],
  },
  {
    id: "cloud-foundation",
    name: "cloud-foundation",
    language: "OpenTofu / Terragrunt",
    description:
      "Multi-account AWS foundational infrastructure publishing Route 53, wildcard ACM, KMS Pulumi state, and least-privilege GitHub OIDC contracts via SSM.",
    url: "https://github.com/PavelStsefanovich/cloud-foundation",
    icon: "layers",
    highlights: ["Terragrunt DAG", "SSM Contracts", "GitHub OIDC"],
  },
  {
    id: "password-manager",
    name: "password-manager",
    language: "Go / Crypto",
    description:
      "Offline, zero-trust password manager storing secrets in a single encrypted .spmv vault (Argon2id + XChaCha20-Poly1305) across desktop GUI, CLI & Android.",
    url: "https://github.com/PavelStsefanovich/password-manager",
    icon: "shield",
    highlights: ["Argon2id", "XChaCha20-Poly1305", "Zero Network"],
  },
  {
    id: "lib_powershell",
    name: "lib_powershell",
    language: "PowerShell",
    description:
      "Modular PowerShell automation library and reusable operational helpers built for fleet configuration, release engineering, and Windows/hybrid workflows.",
    url: "https://github.com/PavelStsefanovich/lib_powershell",
    icon: "terminal",
    highlights: ["Automation", "Fleet Ops", "Reusable Modules"],
  },
];

export const ARCHITECTURE_LAYERS: readonly ArchitectureLayer[] = [
  {
    id: "edge",
    label: "CloudFront OAC",
    route: "HTTPS TLS 1.3 → JS 2.0 Viewer-Request",
    detail:
      "Global edge caching with Origin Access Control, strict AWS-managed Security Headers (HSTS/CSP), and clean SPA URL rewriting.",
    costNote: "~$0/mo · Free Tier CDN",
  },
  {
    id: "spa",
    label: "Private S3 Storage",
    route: "/*, /feed/*, /thumbs/* → Private S3 OAC",
    detail:
      "Zero public S3 access. Static SPA assets and published Field Notes JSON/thumbnails are served straight from the edge with zero database or Lambda hits.",
    costNote: "~$0.01/mo · AES-256",
  },
  {
    id: "api",
    label: "PoW + Lambda SES",
    route: "/api/* → HTTP API (2 req/s) → ARM64 λ → SES",
    detail:
      "Browser Web Worker solves a stateless HMAC-signed SHA-256 Proof-of-Work before SES delivery; Cognito PKCE guards owner Field Notes publishing.",
    costNote: "$0/mo · Zero VPC/NAT",
  },
  {
    id: "foundation",
    label: "OpenTofu + Pulumi",
    route: "cloud-foundation SSM → Pulumi Python",
    detail:
      "Consumes shared Route 53 Hosted Zone, wildcard ACM cert, KMS secrets, and GitHub OIDC deploy role from cloud-foundation via SSM Parameter Store.",
    costNote: "100% IaC · OIDC Deploy",
  },
];

export const CONTACT_TOPICS: readonly ContactTopicOption[] = [
  { id: "recruiting", label: "Role / Recruiting Inquiry", requiresCompany: true },
  { id: "consulting", label: "Architecture / Consulting", requiresCompany: true },
  { id: "open_source", label: "Open-Source / GitHub", requiresCompany: false },
  { id: "general", label: "General Chat", requiresCompany: false },
];
