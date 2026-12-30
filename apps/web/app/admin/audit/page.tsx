"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button, Card } from "@runbase/ui";
import { AdminShell, inputClass, useMe } from "@/components/admin/admin-shell";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { AuditLog, PageResponse } from "@/types";

const PER_PAGE = 50;

export default function AdminAuditPage() {
  const { data: me } = useMe();
  const [action, setAction] = useState("");
  const [user, setUser] = useState("");
  const [page, setPage] = useState(1);
  const params: Record<string, string> = { page: String(page), per_page: String(PER_PAGE) };
  if (action) params.action = action;
  if (user) params.user_email = user;
  const { data, isLoading } = useQuery({
    queryKey: ["audit-logs", params],
    queryFn: () => api.getAuditLogs(params) as Promise<PageResponse<AuditLog>>,
    enabled: me?.role === "admin",
  });

  return (
    <AdminShell title="Audit log">
      <div className="space-y-4">
        <p className="text-sm text-[hsl(var(--muted-foreground))]">
          Every write made through the API or the command line, newest first.
        </p>
        <div className="flex flex-wrap gap-3">
          <div className="w-full sm:w-64">
            <input className={inputClass} placeholder="Action, e.g. job.submit"
              aria-label="Filter by action"
              value={action} onChange={(e) => { setAction(e.target.value); setPage(1); }} />
          </div>
          <div className="w-full sm:w-64">
            <input className={inputClass} placeholder="User email" aria-label="Filter by user"
              value={user} onChange={(e) => { setUser(e.target.value); setPage(1); }} />
          </div>
        </div>
        {isLoading ? (
          <Skeleton className="h-40 w-full" />
        ) : (
          <Card>
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-[hsl(var(--muted-foreground))]">
                <tr>
                  <th className="p-3">When</th>
                  <th className="p-3">Who</th>
                  <th className="p-3">Action</th>
                  <th className="p-3">On</th>
                  <th className="p-3">Detail</th>
                </tr>
              </thead>
              <tbody>
                {(data?.items ?? []).map((row) => (
                  <tr key={row.id} className="border-t border-[hsl(var(--border))] align-top">
                    <td className="p-3 whitespace-nowrap">
                      {row.created_at ? new Date(row.created_at).toLocaleString() : "—"}
                    </td>
                    <td className="p-3">
                      {row.user_email}{" "}
                      <span className="text-xs text-[hsl(var(--muted-foreground))]">
                        {row.user_role}
                      </span>
                    </td>
                    <td className="p-3 font-mono text-xs">{row.action}</td>
                    <td className="p-3 font-mono text-xs">
                      {row.entity_type ? `${row.entity_type} ${row.entity_id ?? ""}` : "—"}
                    </td>
                    <td className="p-3 font-mono text-xs text-[hsl(var(--muted-foreground))]">
                      {row.detail_json ? JSON.stringify(row.detail_json) : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
        <div className="flex items-center gap-3 text-sm">
          <Button size="sm" variant="secondary" disabled={page <= 1}
            onClick={() => setPage(page - 1)}>Newer</Button>
          <span className="text-[hsl(var(--muted-foreground))]">
            Page {data?.meta.page ?? page} of {data?.meta.total_pages ?? 1} ·{" "}
            {data?.meta.total ?? 0} entries
          </span>
          <Button size="sm" variant="secondary"
            disabled={!data || page >= data.meta.total_pages}
            onClick={() => setPage(page + 1)}>Older</Button>
        </div>
      </div>
    </AdminShell>
  );
}
