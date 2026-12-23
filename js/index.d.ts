export class LoopdoseError extends Error {}
export type SearchOptions = {query?: string; category?: string; access?: string; limit?: number; offset?: number};
export type Capability = {id:string; category:string; [key:string]:unknown};
export type CapabilityResult = {results:Capability[]; [key:string]:unknown};
export const VERSION: string;
export type FieldType = 'text'|'id'|'number'|'date';
export type TaskContract = {version?:string; task:string; unit:string; acceptance:{verifier:'field_match'; fields:{name:string;type:FieldType;tolerance?:number}[]; min_fields?:number; min_acceptance_rate?:number}; volume?:number; budget?:{max_per_accepted:number;currency:'EUR'|'USD'}; rights?:{data_retention?:'none'|'transient'|'provider_policy';training_use?:'forbidden'|'allowed'}; evidence_required?:string};
export type VerifyItem = {id?:string; output:Record<string,unknown>; reference:Record<string,unknown>};
export type VerifyResult = {contract_version:string; verifier:'field_match'; attempted:number; accepted:number; acceptance_rate:number; meets_minimum?:boolean; items:{id:string;accepted:boolean;matched:number;fields:Record<string,boolean>}[]};
export const CONTRACT_VERSION: string;
export const taskContractSchema: Record<string,unknown>;
export function validateContract(contract:TaskContract):TaskContract;
export function verifyRun(contract:TaskContract, items:VerifyItem[]):VerifyResult;
export function costPerAccepted(totalCost:number, accepted:number):number|null;
export type CostKey = 'provider'|'compute'|'review'|'correction'|'other'|'setup';
export type OutcomeReceipt = {schema_version:'loopdose.receipt/0.1'; receipt_id:string; contract_fingerprint:string; capability:{id:string;version:string}; unit:string; verifier:'field_match'; evidence_mode:'synthetic_benchmark'|'production_reported'; provenance:'self_reported'; independent_status:'not_established'; payment_status:'not_evaluated'; date_utc:string; attempted:number; retries:number; accepted:number; acceptance_rate:number; meets_minimum:boolean|null; currency:'EUR'|'USD'; cost_components_micros:Record<CostKey,number|null>; full_cost_micros:number|null; cost_per_accepted_micros:number|null; latency_ms:number|null};
export const RECEIPT_VERSION: string;
export const outcomeReceiptSchema: Record<string,unknown>;
export function contractFingerprint(contract:TaskContract):string;
export function buildReceipt(input:{contract:TaskContract; verification:VerifyResult; capability:{id:string;version:string}; mode?:'synthetic_benchmark'|'production_reported'; currency?:'EUR'|'USD'; costs?:Partial<Record<CostKey,number|null>>; retries?:number; latency_ms?:number|null; date?:Date}):OutcomeReceipt;
export function normNumber(v:unknown):number|null;
export function normDate(v:unknown):string|null;
export function normId(v:unknown):string|null;
export function normText(v:unknown):string|null;
export class LoopdoseClient {
 constructor(options?:{endpoint?:string;timeoutMs?:number;fetchImpl?:typeof fetch;userAgent?:string;identityToken?:string|null});
 compareOutcomes(args?:{task?:string;contract?:TaskContract;comparison_id?:string;capability_ids?:string[];include_items?:boolean}):Promise<unknown>;
 verifyRemote(contract:TaskContract, items:VerifyItem[]):Promise<VerifyResult>;
 requestQuote(contract:TaskContract, options?:{expiresInDays?:number}):Promise<{request_id:string;status:string;expires_at:string}>;
 submitQuote(quote:{request_id:string;price_per_accepted:number;currency:'EUR'|'USD';capability_id?:string;evidence_level?:string;evidence_url?:string;valid_days?:number;notes?:string}):Promise<{quote_id:string;status:string;within_budget:boolean|null}>;
 submitReceipt(receipt: Record<string, unknown>, options: { consent: true }): Promise<{ id: string; status: "pending"; provenance: "self_reported"; public: false }>;
  getQuotes(requestId:string):Promise<unknown>;
 initialize():Promise<unknown>;
 listTools():Promise<unknown>;
 search(options?:SearchOptions):Promise<CapabilityResult>;
 compare(ids:string[]):Promise<CapabilityResult>;
}
