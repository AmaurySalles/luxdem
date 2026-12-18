"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import type { FeedbackInput } from "@/lib/api/types";

const KINDS: { value: FeedbackInput["kind"]; label: string }[] = [
  { value: "erroné", label: "C’est faux" },
  { value: "incomplet", label: "Il manque quelque chose" },
  { value: "peu clair", label: "Ce n’est pas clair" },
  { value: "autre", label: "Autre" },
];

/** "Signaler une erreur": POST /api/feedback (`send_feedback` in page_verdict.py today). */
export function FeedbackDialog({ target, label }: { target: string; label: string }) {
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState<FeedbackInput["kind"]>("erroné");
  const [message, setMessage] = useState("");
  const send = useMutation({
    mutationFn: async (input: FeedbackInput) => {
      const res = await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(input),
      });
      if (!res.ok) throw new Error(String(res.status));
    },
  });

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        setOpen(o);
        if (!o) send.reset();
      }}
    >
      <DialogTrigger className="cursor-pointer self-start text-left font-semibold text-brand underline underline-offset-2 hover:text-brand-dark">
        {label}
      </DialogTrigger>
      <DialogContent>
        <DialogTitle className="pr-10 text-xl font-extrabold">{label}</DialogTitle>
        {send.isSuccess ? (
          <p className="mt-4 text-base">Merci. Votre remarque sera lue avant la prochaine publication.</p>
        ) : (
          <form
            className="mt-4 flex flex-col gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              send.mutate({ target, kind, message });
            }}
          >
            <DialogDescription className="text-[15px] text-body">
              Chaque remarque est lue par une personne avant la prochaine publication mensuelle.
            </DialogDescription>
            <fieldset className="flex flex-wrap gap-2">
              <legend className="mb-2 text-sm font-semibold">De quoi s’agit-il ?</legend>
              {KINDS.map((k) => (
                <label
                  key={k.value}
                  className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full border border-line-strong px-3.5 text-sm has-[:checked]:border-ink has-[:checked]:bg-ink has-[:checked]:text-surface"
                >
                  <input
                    type="radio"
                    name="kind"
                    value={k.value}
                    checked={kind === k.value}
                    onChange={() => setKind(k.value)}
                    className="sr-only"
                  />
                  {k.label}
                </label>
              ))}
            </fieldset>
            <label className="flex flex-col gap-2 text-sm font-semibold">
              Votre remarque
              <textarea
                required
                rows={4}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                className="rounded-xl border-[1.5px] border-line-strong p-3 text-base font-normal"
              />
            </label>
            {send.isError && <p className="text-sm text-[#8A1C1C]">L’envoi a échoué. Réessayez dans un instant.</p>}
            <button
              type="submit"
              disabled={send.isPending}
              className="inline-flex h-12 cursor-pointer items-center justify-center self-start rounded-xl bg-brand px-6 font-bold text-surface hover:bg-brand-dark disabled:opacity-60"
            >
              {send.isPending ? "Envoi…" : "Envoyer"}
            </button>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
