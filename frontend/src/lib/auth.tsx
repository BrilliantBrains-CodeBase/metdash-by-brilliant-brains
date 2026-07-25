import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  get,
  mutate,
  setUnauthorizedHandler,
  UnauthorizedError,
  type Me,
} from "./api";

interface AuthState {
  me: Me | null;
  loading: boolean;
  can: (permission: string) => boolean;
  login: (email: string, password: string) => Promise<Me>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  setMe: (me: Me | null) => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const queryClient = useQueryClient();

  const refresh = useCallback(async () => {
    try {
      const data = await get<Me>("/auth/me");
      setMe(data);
    } catch (err) {
      if (!(err instanceof UnauthorizedError)) console.error(err);
      setMe(null);
    } finally {
      setLoading(false);
    }
  }, []);

  // A 401 from any request (session expired/revoked server-side) drops us to
  // the logged-out state and clears cached brand data.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      setMe(null);
      queryClient.clear();
    });
    return () => setUnauthorizedHandler(null);
  }, [queryClient]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const data = await mutate<Me>("/auth/login", "POST", { email, password });
    setMe(data);
    return data;
  }, []);

  const logout = useCallback(async () => {
    try {
      await mutate("/auth/logout", "POST");
    } finally {
      setMe(null);
      queryClient.clear();
    }
  }, [queryClient]);

  const can = useCallback(
    (permission: string) => !!me && me.permissions.includes(permission),
    [me],
  );

  const value = useMemo<AuthState>(
    () => ({ me, loading, can, login, logout, refresh, setMe }),
    [me, loading, can, login, logout, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within an AuthProvider");
  return ctx;
}
