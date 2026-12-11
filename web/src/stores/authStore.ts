import { create } from "zustand";
import type { MemberResponse } from "@/types/dto";

interface AuthState {
  member: MemberResponse | null;
  token: string | null;
  setAuth: (token: string, member: MemberResponse) => void;
  clearAuth: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  member: null,
  // Keycloak 토큰은 메모리에만 둔다. 새로고침하면 initKeycloak이 SSO 세션에서 다시 받는다.
  token: null,
  setAuth: (token, member) => set({ token, member }),
  clearAuth: () => set({ token: null, member: null }),
}));
