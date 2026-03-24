// Shared TypeScript types that mirror the API schemas

export interface PageMeta {
  total: number;
  page: number;
  page_size: number;
}

export interface Page<T> {
  items: T[];
  meta: PageMeta;
}

export interface Study {
  id: string;
  name: string;
  description: string | null;
  organism: string | null;
  modality: string | null;
  created_at: string;
}

export interface Dataset {
  id: string;
  study_id: string;
  name: string;
  description: string | null;
  created_at: string;
}

export interface Sample {
  id: string;
  dataset_id: string;
  name: string;
  condition: string | null;
  disease: string | null;
  organism: string | null;
  created_at: string;
}

export interface Protein {
  id: string;
  uniprot_id: string | null;
  gene_name: string | null;
  name: string;
  organism: string | null;
  created_at: string;
}

export interface PtmSite {
  id: string;
  protein_id: string;
  residue: string;
  position: number;
  modification: string;
  description: string | null;
}

export interface ProteinDetail extends Protein {
  ptm_sites: PtmSite[];
}

export interface JobParam {
  key: string;
  value: string;
}

export interface JobLog {
  sequence: number;
  level: string;
  message: string;
  created_at: string;
}

export interface JobOutput {
  id: string;
  filename: string;
  storage_path: string | null;
  content_type: string | null;
  size_bytes: number | null;
  created_at: string;
}

export interface Job {
  id: string;
  job_type: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface JobDetail extends Job {
  params: JobParam[];
  logs: JobLog[];
  outputs: JobOutput[];
}

export interface SearchResultItem {
  id: string;
  entity_type: string;
  title: string;
  subtitle: string | null;
  url: string | null;
}

export interface SearchResponse {
  items: SearchResultItem[];
  total: number;
  page: number;
  page_size: number;
}
