// Purpose: configure the Next.js website as implementation requirements emerge.

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Preserve the repository's single, human-maintained root AGENTS.md policy.
  agentRules: false,
};

export default nextConfig;
