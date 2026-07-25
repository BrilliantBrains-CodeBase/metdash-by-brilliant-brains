import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQuery } from "@tanstack/react-query";
import { get, setApiBrand, type Brand } from "./api";
import { useAuth } from "./auth";

const STORAGE_KEY = "selected_brand";

interface BrandState {
  brands: Brand[];
  selected: Brand | null;
  selectBrand: (clientId: string) => void;
  loading: boolean;
}

const BrandContext = createContext<BrandState | null>(null);

export function BrandProvider({ children }: { children: ReactNode }) {
  const { me } = useAuth();
  const [selectedId, setSelectedId] = useState<string | null>(
    () => localStorage.getItem(STORAGE_KEY),
  );

  const { data: brands = [], isLoading } = useQuery<Brand[]>({
    queryKey: ["/brands", me?.user_id],
    queryFn: () => get<Brand[]>("/brands"),
    enabled: !!me,
  });

  // Resolve the selected brand against what the user can actually see; fall back
  // to the first available brand if the stored choice is gone or forbidden.
  const selected = useMemo<Brand | null>(() => {
    if (brands.length === 0) return null;
    return brands.find((b) => b.client_id === selectedId) ?? brands[0];
  }, [brands, selectedId]);

  // Keep the api module (and localStorage) in lockstep with the resolved brand
  // so every metric request is scoped before it fires.
  useEffect(() => {
    setApiBrand(selected?.client_id ?? null);
    if (selected) localStorage.setItem(STORAGE_KEY, selected.client_id);
  }, [selected]);

  const value = useMemo<BrandState>(
    () => ({
      brands,
      selected,
      loading: isLoading,
      selectBrand: (clientId: string) => setSelectedId(clientId),
    }),
    [brands, selected, isLoading],
  );

  return <BrandContext.Provider value={value}>{children}</BrandContext.Provider>;
}

export function useBrand(): BrandState {
  const ctx = useContext(BrandContext);
  if (!ctx) throw new Error("useBrand must be used within a BrandProvider");
  return ctx;
}
