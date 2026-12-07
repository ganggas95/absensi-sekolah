import { api } from "../services/api";

export function logoUrlFromApi(path: string | null | undefined): string {
  if (!path) return "/logo.png";
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  const base = api.defaults.baseURL || "";
  const origin = base.replace(/\/api\/v1\/?$/, "");
  return `${origin}${path}`;
}
