import { Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { useDeleteAccount } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Field, Input } from "../components/ui/field";
import { useSession } from "../components/AuthGate";

const gone = [
  "rascunhos, posts agendados e o histórico de publicações",
  "categorias, horários, ajustes e a sua página de links",
  "chaves da Shopee e os logins de cada rede, com o acesso cancelado no Google, TikTok e Meta",
  "vídeos e fotos que você enviou",
  "o seu login no hub",
];

/** Deletes the signed-in person's account at once, after they type their e-mail. */
export function AccountSettings() {
  const session = useSession();
  const remove = useDeleteAccount();
  const [typed, setTyped] = useState("");
  const email = session?.who.email ?? "";
  const matches = typed.trim().toLowerCase() === email.toLowerCase();

  return (
    <div className="space-y-5">
      <div className="max-w-2xl space-y-2 text-sm">
        <p>Apagar a conta remove na hora tudo o que o hub guarda sobre você:</p>
        <ul className="list-disc space-y-1 pl-5 text-muted">
          {gone.map((g) => (
            <li key={g}>{g}</li>
          ))}
        </ul>
        <p className="text-muted">
          Não dá para desfazer. Posts já publicados continuam nas redes; apague-os direto em cada uma, se quiser.
        </p>
      </div>
      <form
        className="flex max-w-xl flex-wrap items-end gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (!matches) return;
          remove.mutate(
            { email: typed },
            {
              onSuccess: () => {
                toast("Conta apagada");
                session?.signOut();
              },
              onError: (err: Error) => toast.error(err.message),
            },
          );
        }}
      >
        <Field label={`Para confirmar, digite ${email}`} className="min-w-64 flex-1">
          <Input
            type="email"
            autoComplete="off"
            spellCheck={false}
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            aria-describedby="apagar-conta-aviso"
          />
        </Field>
        <Button type="submit" variant="danger" disabled={!matches || remove.isPending}>
          <Trash2 /> {remove.isPending ? "Apagando…" : "Apagar minha conta"}
        </Button>
      </form>
      <p id="apagar-conta-aviso" className="sr-only">
        O botão só fica ativo quando o e-mail digitado é o desta conta.
      </p>
    </div>
  );
}
