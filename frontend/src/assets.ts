/**
 * Path to a file in public/, under the site's base path. The base is "/" in development and
 * "/24HNBR_RAG/" on GitHub Pages, so every asset link goes through this helper.
 */
export function asset(path: string): string {
  return `${import.meta.env.BASE_URL}${path.replace(/^\/+/, "")}`;
}
