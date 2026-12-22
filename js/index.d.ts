export declare const DEFAULT_BASE_URL: string;
export declare const CATEGORIES: readonly string[];
export declare const ACCESS_MODES: readonly string[];

export declare class LoopDoseError extends Error {
  status?: number;
}

export interface SearchOptions {
  q?: string;
  category?: string;
  access?: string;
  limit?: number;
  offset?: number;
}

export declare class LoopDose {
  constructor(options?: { baseUrl?: string; fetchImpl?: typeof fetch });
  baseUrl: string;
  search(options?: SearchOptions): Promise<unknown>;
  get(id: string): Promise<unknown>;
  compare(...ids: string[]): Promise<unknown>;
}

export default LoopDose;
