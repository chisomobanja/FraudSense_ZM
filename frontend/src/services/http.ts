import axios, { AxiosInstance } from "axios";

import { AuthSessionStore, authSessionStore } from "./session";

const BASE_URL = import.meta.env.VITE_API_URL || "";

export interface UnauthorizedHandler {
  onUnauthorized(): void;
}

class BrowserUnauthorizedHandler implements UnauthorizedHandler {
  onUnauthorized() {
    window.location.href = "/community";
  }
}

export function createApiClient(
  sessionStore: AuthSessionStore = authSessionStore,
  unauthorizedHandler: UnauthorizedHandler = new BrowserUnauthorizedHandler()
): AxiosInstance {
  const client = axios.create({
    baseURL: `${BASE_URL}/api/v1`,
    headers: { "Content-Type": "application/json" },
  });

  client.interceptors.request.use((config) => {
    const token = sessionStore.getToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  });

  client.interceptors.response.use(
    (response) => response,
    (error) => {
      if (error.response?.status === 401) {
        const url = error.config?.url || "";
        if (!url.includes("/auth/")) {
          sessionStore.clearSession();
          unauthorizedHandler.onUnauthorized();
        }
      }
      return Promise.reject(error);
    }
  );

  return client;
}
