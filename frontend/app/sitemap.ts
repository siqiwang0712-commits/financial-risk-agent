import { origin, routes } from "../lib/project";
export default function sitemap() {
  return Object.keys(routes).map((path) => ({ url: origin + path }));
}
