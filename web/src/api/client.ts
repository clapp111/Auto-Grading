import axios from "axios";
import { keycloak } from "@/lib/keycloak";
import { useAuthStore } from "@/stores/authStore";

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "/api/v1",
  headers: { "Content-Type": "application/json" },
});

apiClient.interceptors.request.use(async (config) => {
  if (keycloak.authenticated) {
    // 만료 30초 전이면 미리 갱신한다. 실패하면 이전 토큰으로 보내고 아래 401 처리에 맡긴다.
    await keycloak.updateToken(30).catch(() => undefined);
  }
  const token = useAuthStore.getState().token;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    const url = err.config?.url ?? "";
    const isAuthRequest =
      url.includes("/auth/login") || url.includes("/auth/signup");
    if (err.response?.status === 401 && !isAuthRequest) {
      useAuthStore.getState().clearAuth();
      window.location.href = "/";
    }
    return Promise.reject(err);
  },
);
