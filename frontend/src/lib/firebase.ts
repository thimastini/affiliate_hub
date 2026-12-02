import { initializeApp } from "firebase/app";
import { type Auth, connectAuthEmulator, getAuth } from "firebase/auth";

/** Local runs sign in against the Auth emulator (test accounts only), never the real project. */
export const usingEmulators = import.meta.env.VITE_FIREBASE_EMULATORS === "1";

let auth: Auth | null = null;

export function getAuthClient(): Auth {
  if (!auth) {
    const app = initializeApp({
      apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
      authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
      projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
      appId: import.meta.env.VITE_FIREBASE_APP_ID,
    });
    auth = getAuth(app);
    if (usingEmulators) connectAuthEmulator(auth, "http://localhost:9099", { disableWarnings: true });
  }
  return auth;
}
