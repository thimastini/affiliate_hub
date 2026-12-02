import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { SignInScreen } from "./AuthGate";

const noop = () => {};
const screen = (status: number, emulators: boolean) =>
  renderToStaticMarkup(<SignInScreen status={status} emulators={emulators} busy={false} onGoogle={noop} onTestUser={noop} />);

describe("SignInScreen", () => {
  it("shows the Google button when the session check returns 401", () => {
    expect(screen(401, false)).toContain("Entrar com Google");
  });
  it("shows the test-user button only with emulators", () => {
    expect(screen(401, true)).toContain("Usuário de teste");
    expect(screen(401, false)).not.toContain("Usuário de teste");
  });
  it("shows the no-access message on 403", () => {
    expect(screen(403, false)).toContain("Este e-mail não tem acesso ao hub.");
    expect(screen(401, false)).not.toContain("não tem acesso");
  });
});
