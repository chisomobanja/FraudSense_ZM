const TOKEN_KEY = "fs_token";
const USER_KEY = "fs_user";

export interface AuthSessionStore {
  getToken(): string | null;
  getUser(): string | null;
  setSession(token: string, user: unknown): void;
  clearSession(): void;
}

class BrowserAuthSessionStore implements AuthSessionStore {
  getToken() {
    return localStorage.getItem(TOKEN_KEY);
  }

  getUser() {
    return localStorage.getItem(USER_KEY);
  }

  setSession(token: string, user: unknown) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  clearSession() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }
}

export const authSessionStore: AuthSessionStore = new BrowserAuthSessionStore();
