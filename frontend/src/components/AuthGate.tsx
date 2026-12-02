import { useQueryClient } from "@tanstack/react-query";
import {
  type Auth,
  GoogleAuthProvider,
  signInWithCredential,
  signInWithPopup,
  signOut as forgetFirebaseLogin,
  type UserCredential,
} from "firebase/auth";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { api, ApiError, SIGNED_OUT } from "../api/client";
import { getAuthClient, usingEmulators } from "../lib/firebase";
import { BrandMark } from "../ui";
import { Button } from "./ui/button";

// The emulator's test account (docker-compose.dev.yml lists it in ALLOWED_EMAILS).
const TEST_USER = { sub: "teste-1", email: "teste@exemplo.com", name: "Usuário de teste", email_verified: true };

interface Who {
  email: string;
  name: string | null;
}

const Session = createContext<{ who: Who; signOut: () => void } | null>(null);
export const useSession = () => useContext(Session);

export function SignInScreen(props: {
  status: number;
  emulators: boolean;
  busy: boolean;
  onGoogle: () => void;
  onTestUser: () => void;
}) {
  const message =
    props.status === 403
      ? "Este e-mail não tem acesso ao hub."
      : props.status !== 401
        ? "Não foi possível falar com o servidor. Tente de novo."
        : null;
  return (
    <main className="grid min-h-screen place-items-center px-5">
      <div className="w-full max-w-sm rounded-2xl bg-surface p-8 ring-1 ring-line">
        <BrandMark className="text-3xl" />
        <h1 className="mt-5 font-display text-2xl font-bold">Achadinhos Hub</h1>
        <p className="mt-1 text-muted">Entre com a sua conta Google para ver os seus rascunhos e resultados.</p>
        {message && (
          <p role="alert" className="mt-5 rounded-lg bg-fail/10 px-3 py-2 text-sm font-medium text-fail">
            {message}
          </p>
        )}
        <div className="mt-6 flex flex-col gap-2">
          <Button variant="primary" size="lg" onClick={props.onGoogle} disabled={props.busy}>
            Entrar com Google
          </Button>
          {props.emulators && (
            <Button size="lg" onClick={props.onTestUser} disabled={props.busy}>
              Usuário de teste
            </Button>
          )}
        </div>
      </div>
    </main>
  );
}

/** Shows the app only to a signed-in person; the session itself is an HttpOnly cookie set by the server. */
export default function AuthGate({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const [who, setWho] = useState<Who | null>(null);
  const [status, setStatus] = useState<number | null>(null); // null while checking
  const [busy, setBusy] = useState(false);

  const ended = useCallback(() => {
    qc.clear(); // the next person never sees the last one's data
    setWho(null);
    setStatus(401);
  }, [qc]);

  useEffect(() => {
    window.addEventListener(SIGNED_OUT, ended);
    api
      .get<Who>("/session")
      .then(setWho)
      .catch((e) => setStatus(e instanceof ApiError ? e.status : 0));
    return () => window.removeEventListener(SIGNED_OUT, ended);
  }, [ended]);

  async function signIn(how: (auth: Auth) => Promise<UserCredential>) {
    let auth: Auth | null = null;
    setBusy(true);
    try {
      auth = getAuthClient(); // throws when the Firebase web config is missing: shown, not swallowed
      const { user } = await how(auth);
      setWho(await api.post<Who>("/session", { id_token: await user.getIdToken() }));
    } catch (e) {
      // Closing the Google window is not an error worth a message.
      if (!(e instanceof Error && "code" in e && String(e.code).startsWith("auth/popup-closed"))) {
        setStatus(e instanceof ApiError ? e.status : 0);
      }
    } finally {
      if (auth) await forgetFirebaseLogin(auth); // the server's cookie is the session; the browser keeps no Firebase login
      setBusy(false);
    }
  }

  const google = () => signIn((auth) => signInWithPopup(auth, new GoogleAuthProvider()));
  // The emulator accepts an unsigned Google ID token: the JSON of the account's claims.
  const testUser = () => signIn((auth) => signInWithCredential(auth, GoogleAuthProvider.credential(JSON.stringify(TEST_USER))));

  const signOut = () => {
    api.delete("/session").catch(() => {}).finally(ended);
  };

  if (who) return <Session.Provider value={{ who, signOut }}>{children}</Session.Provider>;
  if (status === null) return null;
  return <SignInScreen status={status} emulators={usingEmulators} busy={busy} onGoogle={google} onTestUser={testUser} />;
}
