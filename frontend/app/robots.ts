import { origin } from "../lib/project";
export default function robots() {
  return {
    rules: { userAgent: "*", allow: "/", disallow: "/api/" },
    sitemap: origin + "/sitemap.xml",
  };
}
