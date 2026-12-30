"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button, Card } from "@runbase/ui";
import { AdminShell, inputClass, useMe } from "@/components/admin/admin-shell";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { AdminUser } from "@/types";

function CreateUser() {
  const qc = useQueryClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("user");
  const create = useMutation({
    mutationFn: () => api.createUser({ email, password, role }),
    onSuccess: () => {
      toast.success(`Created ${email}`);
      setEmail("");
      setPassword("");
      qc.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });
  return (
    <Card className="p-6">
      <form
        className="grid gap-3 sm:grid-cols-[2fr_2fr_1fr_auto] sm:items-end"
        onSubmit={(e) => {
          e.preventDefault();
          create.mutate();
        }}
      >
        <label className="text-xs space-y-1">
          Email
          <input className={inputClass} type="email" required value={email}
            onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="text-xs space-y-1">
          Password (12+ characters)
          <input className={inputClass} type="password" required minLength={12} value={password}
            autoComplete="new-password" onChange={(e) => setPassword(e.target.value)} />
        </label>
        <label className="text-xs space-y-1">
          Role
          <select className={inputClass} value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="user">user</option>
            <option value="admin">admin</option>
          </select>
        </label>
        <Button type="submit" disabled={create.isPending}>Create user</Button>
      </form>
    </Card>
  );
}

export default function AdminUsersPage() {
  const qc = useQueryClient();
  const { data: me } = useMe();
  const { data, isLoading, error } = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => api.listUsers() as Promise<AdminUser[]>,
    retry: false,
    enabled: me?.role === "admin",
  });
  const update = useMutation({
    mutationFn: ({ id, change }: { id: string; change: Record<string, unknown> }) =>
      api.updateUser(id, change),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-users"] }),
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <AdminShell title="Users">
      {me?.auth_mode !== "jwt" ? (
        <p className="text-sm text-[hsl(var(--muted-foreground))]">
          AUTH_MODE={me?.auth_mode}: there are no user accounts. Set AUTH_MODE=jwt to manage users.
        </p>
      ) : (
        <div className="space-y-6">
          <CreateUser />
          {isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : error ? (
            <p className="text-sm text-red-500">{(error as Error).message}</p>
          ) : (
            <Card>
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-[hsl(var(--muted-foreground))]">
                  <tr>
                    <th className="p-3">Email</th>
                    <th className="p-3">Role</th>
                    <th className="p-3">Status</th>
                    <th className="p-3" />
                  </tr>
                </thead>
                <tbody>
                  {(data ?? []).map((u) => (
                    <tr key={u.id} className="border-t border-[hsl(var(--border))]">
                      <td className="p-3">
                        {u.email}
                        {u.id === me?.id ? (
                          <span className="ml-2 text-xs text-accent-500">you</span>
                        ) : null}
                      </td>
                      <td className="p-3">
                        <select
                          aria-label={`Role of ${u.email}`}
                          className={`${inputClass} w-auto py-1`}
                          value={u.role}
                          disabled={u.id === me?.id}
                          onChange={(e) =>
                            update.mutate({ id: u.id, change: { role: e.target.value } })
                          }
                        >
                          <option value="user">user</option>
                          <option value="admin">admin</option>
                        </select>
                      </td>
                      <td className="p-3">{u.is_active ? "active" : "deactivated"}</td>
                      <td className="p-3 text-right">
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={u.id === me?.id}
                          onClick={() =>
                            update.mutate({ id: u.id, change: { is_active: !u.is_active } })
                          }
                        >
                          {u.is_active ? "Deactivate" : "Reactivate"}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </div>
      )}
    </AdminShell>
  );
}
