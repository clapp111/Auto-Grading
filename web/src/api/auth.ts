import type {
  ApiResponse,
  MemberResponse,
  PresignedUrlResponse,
} from "@/types/dto";
import type { AffiliationRole } from "@/types/enums";
import { apiClient } from "./client";

export const authApi = {
  me: () =>
    apiClient
      .get<ApiResponse<MemberResponse>>("/members/me")
      .then((r) => r.data),

  uploadProfilePresigned: (body: { file_name: string; content_type: string }) =>
    apiClient
      .post<ApiResponse<PresignedUrlResponse>>(
        "/members/me/profile/upload",
        body,
      )
      .then((r) => r.data),

  updateProfile: (body: {
    affiliation?: string;
    affiliation_role?: AffiliationRole;
    profile_url?: string | null;
  }) =>
    apiClient
      .patch<ApiResponse<MemberResponse>>("/members/me", body)
      .then((r) => r.data),
};
