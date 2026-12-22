// Read-only JavaScript client for the LoopDose AI capability pricing index.
// No API key, no dependencies. Requires a global fetch (Node 18+ or browsers).

export const DEFAULT_BASE_URL = "https://nectar-community.netlify.app";
export const CATEGORIES = ["reasoning", "retrieval", "documents", "embeddings", "memory", "data",
  "developer", "verification", "audio", "vision", "language", "compute"];
export const ACCESS_MODES = ["metered", "free-tier", "free-endpoint", "public", "local"];

export class LoopDoseError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "LoopDoseError";
    this.status = status;
  }
}

export class LoopDose {
  constructor({ baseUrl, fetchImpl } = {}) {
    const envUrl = typeof process !== "undefined" ? process.env?.LOOPDOSE_BASE_URL : undefined;
    this.baseUrl = (baseUrl || envUrl || DEFAULT_BASE_URL).replace(/\/+$/, "");
    this.fetch = fetchImpl || globalThis.fetch;
  }

  async #get(path, params = []) {
    const qs = new URLSearchParams(params).toString();
    const url = `${this.baseUrl}${path}${qs ? `?${qs}` : ""}`;
    let res;
    try {
      res = await this.fetch(url, { headers: { Accept: "application/json" } });
    } catch (err) {
      throw new LoopDoseError(`Cannot reach ${this.baseUrl}: ${err.message}`);
    }
    if (!res.ok) throw new LoopDoseError(`HTTP ${res.status} for ${path}`, res.status);
    return res.json();
  }

  search({ q, category, access, limit, offset } = {}) {
    if (q !== undefined && q.length > 200) throw new RangeError("q must be at most 200 characters");
    if (category !== undefined && !CATEGORIES.includes(category)) throw new RangeError(`category must be one of ${CATEGORIES.join(", ")}`);
    if (access !== undefined && !ACCESS_MODES.includes(access)) throw new RangeError(`access must be one of ${ACCESS_MODES.join(", ")}`);
    if (limit !== undefined && (limit < 1 || limit > 100)) throw new RangeError("limit must be between 1 and 100");
    if (offset !== undefined && (offset < 0 || offset > 10000)) throw new RangeError("offset must be between 0 and 10000");
    const params = Object.entries({ q, category, access, limit, offset })
      .filter(([, v]) => v !== undefined).map(([k, v]) => [k, String(v)]);
    return this.#get("/api/capabilities", params);
  }

  get(id) {
    if (!id) throw new RangeError("id is required");
    return this.#get(`/api/capabilities/${encodeURIComponent(id)}`);
  }

  compare(...ids) {
    if (ids.length < 2 || ids.length > 4) throw new RangeError("compare needs between 2 and 4 ids");
    return this.#get("/api/capabilities/compare", ids.map((id) => ["id", String(id)]));
  }
}

export default LoopDose;
