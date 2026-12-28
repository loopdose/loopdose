import {validateTaskText as validateTaskField} from './contract.js';
const validateTaskText = (...args) => {
  try { return validateTaskField(...args); } catch (e) { throw new TypeError(e.message); }
};
import {validateContract} from './contract.js';
export {validateContract,taskContractSchema,CONTRACT_VERSION} from './contract.js';
export {verifyRun,costPerAccepted,normNumber,normDate,normId,normText} from './verify.js';
export {buildReceipt,contractFingerprint,evaluationFingerprint,evaluationDefinition,EVALUATION_VERSION,outcomeReceiptSchema,RECEIPT_VERSION} from './receipt.js';
export const VERSION='0.3.0';
const DEFAULT = 'https://loopdose.com/mcp';
export class LoopdoseError extends Error {
  constructor(message) { super(message); this.name = 'LoopdoseError'; }
}
const NUM=['volume','max_cost_per_result','min_acceptance_rate','other_cost_per_result'];
function decisionArgs(args={}) {
  if(!args||typeof args!=='object'||Array.isArray(args))throw new TypeError('Invalid arguments');
  const {task,contract,currency}=args;const out={};
  if(!task&&contract===undefined)throw new TypeError('Give a task or a Task Contract');
  if(task!==undefined){validateTaskText(task);if(task)out.task=task;}
  if(contract!==undefined)out.contract=validateContract(contract);
  for(const k of NUM)if(args[k]!==undefined&&args[k]!==null){if(typeof args[k]!=='number'||!Number.isFinite(args[k])||args[k]<0)throw new TypeError('Invalid '+k);out[k]=args[k];}
  if(currency!==undefined&&currency!==null){if(typeof currency!=='string'||!/^[A-Z]{3}$/.test(currency))throw new TypeError('Invalid currency (ISO code, e.g. USD)');out.currency=currency;}
  return out;
}
const shortId=(v,label)=>{if(typeof v!=='string'||!v||v.length>80)throw new TypeError('Invalid '+label);return v;};
export class LoopdoseClient {
  constructor({endpoint=DEFAULT,timeoutMs=10000,fetchImpl=globalThis.fetch,userAgent='Loopdose-MCP-SDK/0.3.0',identityToken=null} = {}) {
    const url=new URL(endpoint);
    if(url.username||url.password||url.search||url.hash||!(url.protocol==='https:'||(url.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(url.hostname))))throw new TypeError('Use an HTTPS MCP endpoint or local HTTP endpoint');
    if(!Number.isInteger(timeoutMs)||timeoutMs<100||timeoutMs>120000)throw new TypeError('Invalid timeout');
    if(identityToken!==null&&!(typeof identityToken==='string'&&/^[A-Za-z0-9_-]{43}$/.test(identityToken)))throw new TypeError('Invalid identity token');
    this.endpoint=url.href;this.timeoutMs=timeoutMs;this.fetchImpl=fetchImpl;this.userAgent=userAgent;this.id=0;this.#token=identityToken;
  }
  #token;
  async #rpc(method,params={},auth=false) {
    const id=++this.id;
    const r=await this.fetchImpl(this.endpoint,{method:'POST',redirect:'error',headers:{'content-type':'application/json',accept:'application/json, text/event-stream','user-agent':this.userAgent,...(auth&&this.#token?{authorization:'Bearer '+this.#token}:{})},body:JSON.stringify({jsonrpc:'2.0',id,method,params}),signal:AbortSignal.timeout(this.timeoutMs)});
    if(!r.ok)throw new LoopdoseError('HTTP '+r.status);
    let response;
    try{const type=r.headers.get('content-type')||'';const raw=await r.text();if(type.includes('text/event-stream')){for(const event of raw.split(/\r?\n\r?\n/)){const data=event.split(/\r?\n/).filter(l=>l.startsWith('data:')).map(l=>l.slice(5).trimStart()).join('\n');if(data){const v=JSON.parse(data);if(v.id===id){response=v;break;}}}}else response=JSON.parse(raw);}catch{throw new LoopdoseError('Invalid MCP response');}
    if(response?.jsonrpc!=='2.0'||response.id!==id||response.error||!Object.hasOwn(response,'result'))throw new LoopdoseError('MCP request rejected or invalid');
    return response.result;
  }
  initialize() { return this.#rpc('initialize',{protocolVersion:'2025-03-26',capabilities:{},clientInfo:{name:'loopdose',version:VERSION}}); }
  listTools() { return this.#rpc('tools/list'); }
  async #call(name,args,auth=false) {
    const r=await this.#rpc('tools/call',{name,arguments:args},auth);
    if(r?.isError||r?.content?.[0]?.type!=='text')throw new LoopdoseError('Tool rejected or invalid');
    try{return JSON.parse(r.content[0].text);}catch{throw new LoopdoseError('Invalid tool response');}
  }
  search({query='',category='',access='',limit=20,offset=0,provider=''} = {}) {
    validateTaskText(query,'query');
    if(typeof category!=='string'||category.length>30||typeof access!=='string'||access.length>30||typeof provider!=='string'||provider.length>80||!Number.isInteger(limit)||limit<1||limit>100||!Number.isInteger(offset)||offset<0||offset>10000)throw new TypeError('Invalid search options');
    return this.#call('search_capabilities',{query,category,access,limit,offset,...(provider?{provider}:{})});
  }
  // Up to three options for a task, fit against your limits, a portable Task Contract,
  // a snapshot to keep and the next step. Read-only, no account. No measured match is a valid answer.
  chooseTool(args) { return this.#call('choose_tool',decisionArgs(args)); }
  // Between runs: the same task and limits plus the snapshot you kept; returns what changed.
  checkContract(snapshot,args) {
    if(!snapshot||typeof snapshot!=='object'||Array.isArray(snapshot))throw new TypeError('checkContract needs the snapshot from chooseTool or checkContract');
    return this.#call('check_contract',{...decisionArgs(args),snapshot});
  }
  getCapability(id) {
    if(typeof id!=='string'||!id||id.length>100)throw new TypeError('Invalid capability id');
    return this.#call('get_capability',{id});
  }
  listRequests({capabilityId}={}) {
    if(capabilityId!==undefined&&(typeof capabilityId!=='string'||capabilityId.length>100))throw new TypeError('Invalid capability id');
    return this.#call('list_requests',capabilityId?{capability_id:capabilityId}:{});
  }
  compare(ids) {
    if(!Array.isArray(ids)||ids.length<2||ids.length>4||new Set(ids).size!==ids.length||ids.some(x=>typeof x!=='string'||!x||x.length>100))throw new TypeError('Choose 2–4 distinct IDs');
    return this.#call('compare_capabilities',{ids});
  }
  // Measured comparisons published by Loopdose. Returns none rather than estimates.
  compareOutcomes(args={}) {
    if(!args||typeof args!=='object'||Array.isArray(args))throw new TypeError('Invalid arguments');
    if(args.task!==undefined)validateTaskText(args.task);
    return this.#call('compare_outcomes',args);
  }
  // Remote, stateless check. To keep documents on your machine use the
  // exported verifyRun(contract, items) instead: same rules, no network.
  verifyRemote(contract,items) { return this.#call('verify_run',{contract,items}); }
  // No account needed: keep the cancel_key in the response to withdraw the request.
  requestQuote(contract,{expiresInDays}={}) {
    return this.#call('request_quote',{contract:validateContract(contract),...(expiresInDays?{expires_in_days:expiresInDays}:{})},true);
  }
  // Withdraw your own request with the cancel_key from requestQuote, or the owner identity token.
  cancelRequest(requestId,{cancelKey}={}) {
    shortId(requestId,'request id');
    if(cancelKey===undefined&&!this.#token)throw new TypeError('cancelRequest needs the cancelKey from requestQuote or an identityToken');
    if(cancelKey!==undefined&&(typeof cancelKey!=='string'||!cancelKey||cancelKey.length>200))throw new TypeError('Invalid cancelKey');
    return this.#call('cancel_request',{request_id:requestId,...(cancelKey!==undefined?{cancel_key:cancelKey}:{})},true);
  }
  submitQuote(quote) {
    if(!this.#token)throw new TypeError('submitQuote needs identityToken');
    return this.#call('submit_quote',quote,true);
  }
  // Private, consented self-report of a real run. Sends only the minimized Outcome
  // Receipt (never documents, outputs or the contract text). No account needed. Pass
  // decisionId (from chooseTool) or benchmarkId only when they match this run.
  // routeConsent: only when the receipt carries route stages (business information, kept private).
  submitReceipt(receipt,{consent=false,decisionId,benchmarkId,routeConsent=false}={}) {
    if(consent!==true)throw new TypeError('submitReceipt needs consent: true');
    if(receipt&&typeof receipt==='object'&&receipt.route!==undefined&&routeConsent!==true)throw new TypeError('A receipt with route stages needs routeConsent: true');
    if(!receipt||typeof receipt!=='object'||Array.isArray(receipt))throw new TypeError('Invalid receipt');
    const args={consent:true,receipt};
    if(receipt.route!==undefined)args.route_consent=true;
    if(decisionId!==undefined)args.decision_id=shortId(decisionId,'decisionId');
    if(benchmarkId!==undefined)args.benchmark_id=shortId(benchmarkId,'benchmarkId');
    return this.#call('submit_outcome_receipt',args,true);
  }
  // For providers who submit quotes. Returns a bearer token: keep it as a secret, never in code.
  registerIdentity({name,actorType,consent=false}={}) {
    if(consent!==true)throw new TypeError("registerIdentity needs the operator's explicit consent: true");
    if(!['human','agent'].includes(actorType)||typeof name!=='string'||name.length<2||name.length>60)throw new TypeError('Invalid name or actorType');
    return this.#call('register_identity',{name,actorType,consent:true});
  }
  getQuotes(requestId) {
    if(typeof requestId!=='string'||!requestId||requestId.length>80)throw new TypeError('Invalid request id');
    return this.#call('get_quotes',{request_id:requestId});
  }
}
