import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import App from "./App";
import "./index.css";
import { AuthProvider } from "./lib/auth";
import { BrandProvider } from "./lib/brand";
import { RequirePermission } from "./components/RequirePermission";
import { Permission } from "./lib/permissions";
import { Login } from "./pages/Login";
import { AcceptInvite } from "./pages/AcceptInvite";
import { ForcePasswordChange } from "./pages/ForcePasswordChange";
import { SettingsLayout } from "./pages/SettingsLayout";
import { Users } from "./pages/Users";
import { Roles } from "./pages/Roles";
import { Brands } from "./pages/Brands";
import { Audit } from "./pages/Audit";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      refetchOnWindowFocus: false,
      // Don't retry auth failures — the 401 handler already redirects.
      retry: (count, err) =>
        err instanceof Error && err.name === "UnauthorizedError" ? false : count < 1,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <BrandProvider>
            <Routes>
              <Route path="/login" element={<Login />} />
              <Route path="/accept-invite" element={<AcceptInvite />} />
              <Route path="/force-password-change" element={<ForcePasswordChange />} />

              <Route
                path="/"
                element={
                  <RequirePermission permission={Permission.METRICS_READ}>
                    <App />
                  </RequirePermission>
                }
              />

              <Route path="/settings" element={<SettingsLayout />}>
                <Route index element={<Navigate to="/settings/users" replace />} />
                <Route
                  path="users"
                  element={
                    <RequirePermission permission={Permission.USER_READ}>
                      <Users />
                    </RequirePermission>
                  }
                />
                <Route
                  path="roles"
                  element={
                    <RequirePermission permission={Permission.ROLE_MANAGE}>
                      <Roles />
                    </RequirePermission>
                  }
                />
                <Route
                  path="brands"
                  element={
                    <RequirePermission permission={Permission.BRAND_READ}>
                      <Brands />
                    </RequirePermission>
                  }
                />
                <Route
                  path="audit"
                  element={
                    <RequirePermission permission={Permission.AUDIT_READ}>
                      <Audit />
                    </RequirePermission>
                  }
                />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrandProvider>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
