/**
 * The address of the site, for what a search engine or a link preview needs in full. Vercel gives the one that people
 * use, also to a build that is only a preview. On a PC it is that of `npm run dev`.
 */
export const siteUrl = (env: Record<string, string | undefined> = process.env): string =>
  env.VERCEL_PROJECT_PRODUCTION_URL ? `https://${env.VERCEL_PROJECT_PRODUCTION_URL}` : "http://localhost:3000";
