/**
 * lib/api/payment.api.ts
 */
import { api } from "@/lib/api-client";
import type { APIResponse, Payment } from "@/types";

export type PaymentMethod = "PAYNOW" | "ECOCASH" | "ONEMONEY" | "CASH";

export interface InitiatePaymentPayload {
  order_id:      string;
  method:        PaymentMethod;
  mobile_number?: string;
  return_url?:   string;
}

export const paymentApi = {
  initiate: (payload: InitiatePaymentPayload) =>
    api.post<APIResponse<Payment>>("/payments/initiate/", payload),

  getStatus: (orderId: string) =>
    api.get<APIResponse<{
      payment_id:   string;
      status:       string;
      amount:       string;
      is_confirmed: boolean;
      redirect_url: string | null;
      order_id:     string;
      order_status: string;
    }>>(`/payments/order/${orderId}/status/`),

  getDetail: (orderId: string) =>
    api.get<APIResponse<Payment>>(`/payments/order/${orderId}/`),

  retry: (paymentId: string) =>
    api.post<APIResponse<Payment>>(`/payments/${paymentId}/retry/`, {}),

  handleReturn: (ref: string) =>
    api.get<APIResponse<Payment>>(`/payments/return/?ref=${ref}`),
};
