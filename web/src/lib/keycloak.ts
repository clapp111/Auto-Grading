import Keycloak from "keycloak-js";
import { useAuthStore } from "@/stores/authStore";

// 기본값은 Visafe backend/compose.yaml의 Keycloak과 realm(sso-demo)이다.
export const keycloak = new Keycloak({
  url: import.meta.env.VITE_KEYCLOAK_URL ?? "http://localhost:8180",
  realm: import.meta.env.VITE_KEYCLOAK_REALM ?? "sso-demo",
  clientId: import.meta.env.VITE_KEYCLOAK_CLIENT_ID ?? "grading-web",
});

/**
 * 숨은 iframe으로 Keycloak SSO 세션을 확인한다.
 * 다른 서비스(Visafe)에서 이미 로그인했다면 로그인 화면 없이 바로 토큰을 받는다.
 */
export async function initKeycloak(): Promise<void> {
  keycloak.onAuthRefreshSuccess = () =>
    useAuthStore.setState({ token: keycloak.token ?? null });
  // 다른 서비스에서 로그아웃해 SSO 세션이 끝난 경우 (세션 확인 iframe)
  keycloak.onAuthLogout = () => {
    useAuthStore.getState().clearAuth();
    window.location.href = "/";
  };

  const authenticated = await keycloak.init({
    onLoad: "check-sso",
    pkceMethod: "S256",
    silentCheckSsoRedirectUri: `${window.location.origin}/silent-check-sso.html`,
  });
  if (authenticated) useAuthStore.setState({ token: keycloak.token ?? null });
}

export function login(redirectPath = "/dashboard") {
  return keycloak.login({ redirectUri: window.location.origin + redirectPath });
}

/** Keycloak SSO 세션을 끝낸다. 같은 SSO를 쓰는 Visafe도 함께 로그아웃된다. */
export function logout() {
  return keycloak.logout({ redirectUri: `${window.location.origin}/` });
}
