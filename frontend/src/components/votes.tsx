"use client";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { LawDetail, VoteRow } from "@/lib/api/types";

const VOTE_STYLE: Record<VoteRow["vote"], string> = {
  Pour: "bg-[#DDF3E6] text-[#135C33]",
  Contre: "bg-[#FBDADA] text-[#8A1C1C]",
  Abstention: "bg-[#E7E9ED] text-[#3B4452]",
};

function VoteTable({ rows, first, third }: { rows: VoteRow[]; first: string; third: string }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-line">
      <table className="w-full min-w-[460px] border-collapse text-[15px]">
        <thead>
          <tr className="bg-soft text-left">
            <th className="px-4 py-3">{first}</th>
            <th className="px-4 py-3">Vote</th>
            <th className="px-4 py-3">{third}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.name} className="border-t border-line">
              <td className="px-4 py-3 font-semibold">{r.name}</td>
              <td className="px-4 py-3">
                <span className={`rounded-md px-2 py-1 text-[13px] font-bold ${VOTE_STYLE[r.vote]}`}>{r.vote}</span>
              </td>
              <td className="px-4 py-3 text-muted">{r.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Votes({ votes }: { votes: NonNullable<LawDetail["votes"]> }) {
  const total = votes.for + votes.against + votes.abstain;
  return (
    <div className="flex flex-col gap-3.5">
      <div className="flex flex-wrap gap-3">
        {(
          [
            ["Pour", votes.for, "bg-[#DDF3E6] text-[#135C33]"],
            ["Contre", votes.against, "bg-[#FBDADA] text-[#8A1C1C]"],
            ["Abstention", votes.abstain, "bg-[#E7E9ED] text-[#3B4452]"],
          ] as const
        ).map(([label, n, cls]) => (
          <div key={label} className={`flex-[1_1_140px] rounded-xl p-4 ${cls}`}>
            <div className="text-[28px] font-extrabold">{n}</div>
            <div className="text-sm">{label}</div>
          </div>
        ))}
      </div>
      <div aria-hidden className="flex h-3 overflow-hidden rounded-full">
        <span style={{ width: `${(votes.for / total) * 100}%` }} className="bg-[#2F8F5B]" />
        <span style={{ width: `${(votes.against / total) * 100}%` }} className="bg-[#9B2C2C]" />
        <span style={{ width: `${(votes.abstain / total) * 100}%` }} className="bg-[#C3C9D2]" />
      </div>
      <Tabs defaultValue="party" className="mt-1.5 flex flex-col gap-3.5">
        <TabsList aria-label="Vue des votes">
          <TabsTrigger value="party">Par parti</TabsTrigger>
          <TabsTrigger value="deputy">Par député</TabsTrigger>
        </TabsList>
        <TabsContent value="party">
          <VoteTable rows={votes.by_party} first="Groupe" third="Détail" />
        </TabsContent>
        <TabsContent value="deputy">
          <VoteTable rows={votes.by_deputy} first="Député" third="Présence" />
        </TabsContent>
      </Tabs>
    </div>
  );
}
