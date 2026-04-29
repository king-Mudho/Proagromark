/**
 * services/payment.service.ts (Mobile)
 */
import { apiRequest } from "./api-client";
import type { APIResponse, Payment } from "@/types";

export const paymentService = {
  initiate: (data: {
    order_id: string; method: string;
    mobile_number?: string; return_url?: string;
  }) => apiRequest<APIResponse<Payment>>("post", "/payments/initiate/", data),

  getStatus: (orderId: string) =>
    apiRequest<APIResponse<{
      status: string; is_confirmed: boolean;
      redirect_url: string | null; order_status: string;
    }>>("get", `/payments/order/${orderId}/status/`),

  retry: (paymentId: string) =>
    apiRequest<APIResponse<Payment>>("post", `/payments/${paymentId}/retry/`, {}),
};
