import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";
import { initKeycloak } from "@/lib/keycloak";
import { router } from "@/router";
import "./styles/index.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 1000 * 30,
    },
  },
});

// PrivateRoute가 토큰 유무로 바로 판단하도록 SSO 세션을 먼저 확인한 뒤 그린다.
// Keycloak에 연결하지 못하면 로그인하지 않은 상태로 그린다.
void initKeycloak()
  .catch(() => undefined)
  .finally(() => {
    createRoot(document.getElementById("root")!).render(
      <StrictMode>
        <QueryClientProvider client={queryClient}>
          <RouterProvider router={router} />
          <Toaster richColors position="top-right" />
        </QueryClientProvider>
      </StrictMode>,
    );
  });
