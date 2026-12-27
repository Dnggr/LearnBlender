import type { MetadataRoute } from "next";
import { LESSONS } from "@/lib/allLessons";
import { siteUrl } from "@/lib/siteUrl";

const PAGES = ["", "/learn", "/review", "/keys", "/modifiers", "/extension", "/resources"];

/** Every page for search engines. The result page is not one: it is empty without a result. */
export default function sitemap(): MetadataRoute.Sitemap {
  return [...PAGES, ...LESSONS.map(({ id }) => `/learn/${id}`)].map((path) => ({ url: siteUrl() + path }));
}
