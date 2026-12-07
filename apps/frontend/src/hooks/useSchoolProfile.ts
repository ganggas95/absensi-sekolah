import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";
import type { SchoolPublicProfile } from "../types";
import { logoUrlFromApi } from "../lib/schoolLogo";

const FALLBACK_NAME = "SMPI Bina Cendekia Aqwam";
const FALLBACK_SHORT_NAME = "SMPI";

export function useSchoolProfile() {
  const query = useQuery<SchoolPublicProfile>({
    queryKey: ["school-profile", "public"],
    queryFn: async () => (await api.get("/school-profile/public")).data,
    staleTime: 5 * 60 * 1000,
    retry: 1,
  });
  const profile = query.data;
  const name = profile?.name || FALLBACK_NAME;
  const shortName =
    profile?.short_name || name.split(" ").filter(Boolean)[0] || FALLBACK_SHORT_NAME;
  return {
    profile,
    name,
    shortName,
    logoUrl: logoUrlFromApi(profile?.logo_url),
    isLoading: query.isLoading,
  };
}
