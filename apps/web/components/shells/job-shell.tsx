"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useCreateJob } from "@/hooks/use-jobs";

export function JobSubmitForm() {
  const [jobType, setJobType] = useState("global");
  const [seqA, setSeqA] = useState("");
  const [seqB, setSeqB] = useState("");
  const createJob = useCreateJob();

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    createJob.mutate({ job_type: jobType, sequence_a: seqA, sequence_b: seqB });
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm max-w-2xl"
    >
      <h2 className="text-base font-medium text-gray-900">Submit Alignment Job</h2>

      <div className="mt-4 grid grid-cols-3 gap-2">
        {["global", "local", "lcs"].map((type) => (
          <button
            key={type}
            type="button"
            onClick={() => setJobType(type)}
            className={`rounded-md border px-3 py-2 text-sm font-medium transition-colors ${
              jobType === type
                ? "border-accent-600 bg-accent-50 text-accent-700"
                : "border-gray-200 text-gray-600 hover:border-gray-300"
            }`}
          >
            {type}
          </button>
        ))}
      </div>

      <div className="mt-4 space-y-3">
        <div>
          <label className="block text-xs font-medium text-gray-500 mb-1">Sequence A (FASTA)</label>
          <textarea
            className="w-full rounded-md border border-gray-200 p-2 font-mono text-xs text-gray-800 focus:outline-none focus:ring-2 focus:ring-accent-600"
            rows={4}
            placeholder=">seq_a&#10;MKTLLLTLVVVTIVLAFLSS…"
            value={seqA}
            onChange={(e) => setSeqA(e.target.value)}
            required
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-500 mb-1">Sequence B (FASTA)</label>
          <textarea
            className="w-full rounded-md border border-gray-200 p-2 font-mono text-xs text-gray-800 focus:outline-none focus:ring-2 focus:ring-accent-600"
            rows={4}
            placeholder=">seq_b&#10;MKTLLLTLVVVTIVLAFLSS…"
            value={seqB}
            onChange={(e) => setSeqB(e.target.value)}
            required
          />
        </div>
      </div>

      <div className="mt-4 flex items-center gap-3">
        <Button type="submit" disabled={createJob.isPending}>
          {createJob.isPending ? "Submitting…" : "Submit"}
        </Button>
        {createJob.isSuccess && (
          <span className="text-xs text-green-600">
            Job submitted — <a href={`/jobs/${createJob.data?.id}`} className="underline">view</a>
          </span>
        )}
        {createJob.isError && (
          <span className="text-xs text-red-500">Failed to submit.</span>
        )}
      </div>
    </form>
  );
}
