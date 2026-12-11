import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

export function useOptions() {
  return useQuery({ queryKey: ["options"], queryFn: api.options, staleTime: Infinity }).data;
}

export function useCountryName() {
  const data = useOptions();
  return (code: string) => data?.countries.find((c) => c.code === code)?.name ?? code;
}

export function useIso3() {
  const data = useOptions();
  return (code: string) => data?.countries.find((c) => c.code === code)?.iso3 ?? code;
}
