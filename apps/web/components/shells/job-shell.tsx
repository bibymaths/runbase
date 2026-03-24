"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { useCreateJob } from "@/hooks/use-jobs";

export function JobSubmitForm() {
  const [jobType, setJobType] = useState("global");
  const [seqA, setSeqA] = useState("");
  const [seqB, setSeqB] = useState("");
  const createJob = useCreateJob();

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    createJob.mutate({ job_type: jobType, sequence_a: seqA, sequence_b: seqB });
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="border border-gray-100 rounded-md p-7 max-w-2xl"
    >
      <h2 className="text-sm font-semibold text-gray-900">Submit Alignment Job</h2>

      <div className="mt-5 inline-flex gap-1 p-1 bg-gray-50 rounded-md">
        {["global", "local", "lcs"].map((type) => (
          <button
            key={type}
            type="button"
            onClick={() => setJobType(type)}
            className={`px-4 py-1.5 text-xs font-medium rounded transition-colors ${
              jobType === type
                ? "bg-white text-gray-900 shadow-sm border border-gray-200"
                : "text-gray-500 hover:text-gray-800"
            }`}
          >
            {type}
          </button>
        ))}
      </div>

      <div className="mt-5 space-y-4">
        <div>
          <label className="block text-xs font-medium text-gray-400 mb-1.5">Sequence A (FASTA)</label>
          <textarea
            className="w-full rounded-md border border-gray-200 p-3 font-mono text-xs text-gray-800 placeholder:text-gray-400 focus:outline-none focus:ring-1 focus:ring-accent-600 focus:border-accent-600 transition-colors resize-none"
            rows={4}
            placeholder={">seq_a\nMKTLLLTLVVVTIVLAFLSS…"}
            value={seqA}
            onChange={(e) => setSeqA(e.target.value)}
            required
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-400 mb-1.5">Sequence B (FASTA)</label>
          <textarea
            className="w-full rounded-md border border-gray-200 p-3 font-mono text-xs text-gray-800 placeholder:text-gray-400 focus:outline-none focus:ring-1 focus:ring-accent-600 focus:border-accent-600 transition-colors resize-none"
            rows={4}
            placeholder={">seq_b\nMKTLLLTLVVVTIVLAFLSS…"}
            value={seqB}
            onChange={(e) => setSeqB(e.target.value)}
            required
          />
        </div>
      </div>

      <div className="mt-5 flex items-center gap-4">
        <Button type="submit" disabled={createJob.isPending}>
          {createJob.isPending ? "Submitting…" : "Submit"}
        </Button>
        {createJob.isSuccess && (
          <span className="text-xs text-green-600">
            Submitted —{" "}
            <Link href={`/jobs/${createJob.data?.id}`} className="underline">
              view job
            </Link>
          </span>
        )}
        {createJob.isError && (
          <span className="text-xs text-red-500">Failed to submit.</span>
        )}
      </div>
    </form>
  );
}
