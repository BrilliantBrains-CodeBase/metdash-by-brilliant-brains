import { useQuery } from "@tanstack/react-query";
import { get, type PermissionInfo, type RoleDef } from "./api";

/** Role list from the backend (built-in + custom). Drives assignment pickers
 *  and the Roles editor. Requires user:read, which every user-managing role has. */
export function useRoles() {
  const query = useQuery<RoleDef[]>({
    queryKey: ["/roles"],
    queryFn: () => get<RoleDef[]>("/roles"),
  });
  const roles = query.data ?? [];
  const byKey = new Map(roles.map((r) => [r.key, r]));
  return { roles, byKey, loading: query.isLoading };
}

/** The assignable-permission catalog (reserved powers excluded), for the editor. */
export function usePermissionCatalog(enabled: boolean) {
  return useQuery<PermissionInfo[]>({
    queryKey: ["/permissions"],
    queryFn: () => get<PermissionInfo[]>("/permissions"),
    enabled,
  });
}

/** Roles an actor may grant/manage: strictly lower rank than their own. */
export function assignable(roles: RoleDef[], myRank: number): RoleDef[] {
  return roles.filter((r) => r.rank < myRank).sort((a, b) => b.rank - a.rank);
}

export function roleLabel(byKey: Map<string, RoleDef>, key: string): string {
  return byKey.get(key)?.name ?? key;
}
