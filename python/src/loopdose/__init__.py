"""Client and local verifier for Loopdose.

Read the capability index and measured outcome comparisons, verify results
against a Task Contract on your own machine, and request or submit quotes.
"""
import json
import re
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

from .receipt import (EVALUATION_VERSION, RECEIPT_VERSION, build_receipt, contract_fingerprint,  # noqa: F401
                      evaluation_definition, evaluation_fingerprint)
from .measure import MAX_DOCUMENTS, Runner, measure_sample  # noqa: F401
from .trace import TraceSession, Tracer, evaluation_name, trace  # noqa: F401
from .verify import (CONTRACT_VERSION, ContractError, cost_per_accepted, norm_date, norm_id,  # noqa: F401
                     norm_number, norm_text, validate_contract, verify_run)

__version__ = "0.6.0"
DEFAULT_ENDPOINT = "https://loopdose.com/mcp"


class LoopdoseError(Exception):
    """HTTP, protocol, or tool response was unavailable or invalid."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "Redirect refused", headers, fp)


def _decision_args(task, contract, volume, max_cost_per_result, currency, min_acceptance_rate,
                   other_cost_per_result):
    if not task and contract is None:
        raise ValueError("Give a task or a Task Contract")
    args = {}
    if task:
        if not isinstance(task, str) or len(task) > 500:
            raise ValueError("Invalid task")
        args["task"] = task
    if contract is not None:
        args["contract"] = validate_contract(contract)
    for key, value in (("volume", volume), ("max_cost_per_result", max_cost_per_result),
                       ("min_acceptance_rate", min_acceptance_rate),
                       ("other_cost_per_result", other_cost_per_result)):
        if value is not None:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise ValueError("Invalid " + key)
            args[key] = value
    if currency is not None:
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValueError("Invalid currency (ISO code, e.g. USD)")
        args["currency"] = currency
    return args


class Client:
    def __init__(self, endpoint=DEFAULT_ENDPOINT, timeout=10,
                 user_agent="Loopdose-MCP-SDK/0.6.0", opener=None, identity_token=None):
        url = urlsplit(endpoint)
        if (not url.hostname or url.username or url.password or url.query or url.fragment
                or not (url.scheme == "https" or (url.scheme == "http" and
                        url.hostname in ("localhost", "127.0.0.1", "::1")))):
            raise ValueError("Use an HTTPS MCP endpoint or local HTTP endpoint")
        if not isinstance(timeout, (int, float)) or not 0.1 <= timeout <= 120:
            raise ValueError("Invalid timeout")
        if identity_token is not None and not (isinstance(identity_token, str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", identity_token)):
            raise ValueError("Invalid identity token")
        self._token = identity_token
        self.endpoint, self.timeout, self.user_agent = endpoint, timeout, user_agent
        self._opener = opener or build_opener(_NoRedirect())
        self._id = 0

    def _rpc(self, method, params=None, auth=False):
        self._id += 1
        request_id = self._id
        req = Request(self.endpoint, data=json.dumps({
            "jsonrpc": "2.0", "id": request_id, "method": method,
            "params": params or {}
        }).encode(), method="POST", headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": self.user_agent,
            **({"Authorization": "Bearer " + self._token} if auth and self._token else {})
        })
        try:
            with self._opener.open(req, timeout=self.timeout) as r:
                body = r.read(8 * 1024 * 1024 + 1)
                if len(body) > 8 * 1024 * 1024:
                    raise LoopdoseError("Response exceeds limit")
                raw = body.decode("utf-8")
                content_type = r.headers.get("Content-Type", "")
        except HTTPError as exc:
            raise LoopdoseError("HTTP " + str(exc.code)) from None
        except (URLError, TimeoutError, UnicodeError):
            raise LoopdoseError("Transport error") from None
        try:
            if "text/event-stream" in content_type:
                value = None
                for event in raw.replace("\r\n", "\n").split("\n\n"):
                    data = "\n".join(line[5:].lstrip() for line in event.splitlines()
                                     if line.startswith("data:"))
                    if data:
                        candidate = json.loads(data)
                        if candidate.get("id") == request_id:
                            value = candidate
                            break
            else:
                value = json.loads(raw)
            if (not isinstance(value, dict) or value.get("jsonrpc") != "2.0"
                    or value.get("id") != request_id or "error" in value or "result" not in value):
                raise ValueError()
            return value["result"]
        except (ValueError, AttributeError, TypeError):
            raise LoopdoseError("MCP request rejected or invalid") from None

    def initialize(self):
        return self._rpc("initialize", {"protocolVersion": "2025-03-26",
                         "capabilities": {}, "clientInfo": {"name": "loopdose", "version": __version__}})

    def list_tools(self):
        return self._rpc("tools/list")

    def _call(self, name, args, auth=False):
        value = self._rpc("tools/call", {"name": name, "arguments": args}, auth)
        try:
            if value.get("isError") or value["content"][0]["type"] != "text":
                raise ValueError()
            return json.loads(value["content"][0]["text"])
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            raise LoopdoseError("Tool rejected or invalid") from None

    def search(self, query="", category="", access="", limit=20, offset=0, provider=""):
        if (not isinstance(query, str) or len(query) > 200
                or not isinstance(category, str) or len(category) > 30
                or not isinstance(access, str) or len(access) > 30
                or not isinstance(provider, str) or len(provider) > 80
                or type(limit) is not int or not 1 <= limit <= 100
                or type(offset) is not int or not 0 <= offset <= 10000):
            raise ValueError("Invalid search options")
        args = {"query": query, "category": category, "access": access, "limit": limit, "offset": offset}
        if provider:
            args["provider"] = provider
        return self._call("search_capabilities", args)

    def choose_tool(self, task="", contract=None, volume=None, max_cost_per_result=None, currency=None,
                    min_acceptance_rate=None, other_cost_per_result=None):
        """Up to three options for a task, whether each fits your limits, a portable Task Contract,
        a snapshot to keep and the next step. Read-only, no account. No measured match is a valid answer."""
        return self._call("choose_tool", _decision_args(task, contract, volume, max_cost_per_result, currency,
                                                        min_acceptance_rate, other_cost_per_result))

    def check_contract(self, snapshot, task="", contract=None, volume=None, max_cost_per_result=None,
                       currency=None, min_acceptance_rate=None, other_cost_per_result=None):
        """Between runs: send the same task and limits plus the snapshot you kept; get what changed."""
        if not isinstance(snapshot, dict):
            raise ValueError("check_contract needs the snapshot from choose_tool or check_contract")
        args = _decision_args(task, contract, volume, max_cost_per_result, currency,
                              min_acceptance_rate, other_cost_per_result)
        args["snapshot"] = snapshot
        return self._call("check_contract", args)

    def get_capability(self, capability_id):
        if not isinstance(capability_id, str) or not capability_id or len(capability_id) > 100:
            raise ValueError("Invalid capability id")
        return self._call("get_capability", {"id": capability_id})

    def list_requests(self, capability_id=None):
        args = {}
        if capability_id:
            if not isinstance(capability_id, str) or len(capability_id) > 100:
                raise ValueError("Invalid capability id")
            args["capability_id"] = capability_id
        return self._call("list_requests", args)

    def compare(self, ids):
        if (not isinstance(ids, (list, tuple)) or not 2 <= len(ids) <= 4
                or any(not isinstance(x, str) or not x or len(x) > 100 for x in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("Choose 2–4 distinct IDs")
        return self._call("compare_capabilities", {"ids": list(ids)})

    def compare_outcomes(self, task="", comparison_id="", capability_ids=None, include_items=False):
        """Measured comparisons published by Loopdose. Returns none rather than estimates."""
        args = {}
        if task:
            args["task"] = str(task)[:300]
        if comparison_id:
            args["comparison_id"] = str(comparison_id)[:80]
        if capability_ids:
            args["capability_ids"] = [str(x)[:80] for x in capability_ids][:10]
        if include_items:
            args["include_items"] = True
        return self._call("compare_outcomes", args)

    def verify_remote(self, contract, items):
        """Stateless check on the server. To keep data local use loopdose.verify_run instead."""
        return self._call("verify_run", {"contract": contract, "items": items})

    def request_quote(self, contract, expires_in_days=None):
        """No account needed: keep the cancel_key in the response to withdraw the request.
        With an identity_token the request is tied to that identity instead."""
        args = {"contract": validate_contract(contract)}
        if expires_in_days:
            args["expires_in_days"] = expires_in_days
        return self._call("request_quote", args, auth=True)

    def cancel_request(self, request_id, cancel_key=None):
        """Withdraw your own request: the cancel_key from request_quote, or the owner identity_token."""
        if not isinstance(request_id, str) or not request_id or len(request_id) > 80:
            raise ValueError("Invalid request id")
        if cancel_key is None and not self._token:
            raise ValueError("cancel_request needs the cancel_key from request_quote or an identity_token")
        args = {"request_id": request_id}
        if cancel_key is not None:
            if not isinstance(cancel_key, str) or not cancel_key or len(cancel_key) > 200:
                raise ValueError("Invalid cancel_key")
            args["cancel_key"] = cancel_key
        return self._call("cancel_request", args, auth=True)

    def submit_quote(self, request_id, price_per_accepted, currency, **extra):
        if not self._token:
            raise ValueError("submit_quote needs identity_token")
        return self._call("submit_quote", {"request_id": request_id, "price_per_accepted": price_per_accepted,
                                           "currency": currency, **extra}, auth=True)

    def submit_receipt(self, receipt, consent=False, decision_id=None, benchmark_id=None, route_consent=False):
        """Private, consented self-report of a real run: only the minimized Outcome Receipt is sent.
        No account needed. decision_id (from choose_tool) or benchmark_id only when they match this run.
        The answer gives your position next to the measured options under the same rule.
        An own route (capability id own.<name>) needs an identity token and stays unreviewed;
        route stages are sent only with route_consent=True (business information, kept private)."""
        if consent is not True:
            raise ValueError("submit_receipt needs consent=True")
        if not isinstance(receipt, dict):
            raise ValueError("Invalid receipt")
        if "route" in receipt and route_consent is not True:
            raise ValueError("A receipt with route stages needs route_consent=True")
        args = {"consent": True, "receipt": receipt}
        if "route" in receipt:
            args["route_consent"] = True
        for key, value in (("decision_id", decision_id), ("benchmark_id", benchmark_id)):
            if value is not None:
                if not isinstance(value, str) or not value or len(value) > 80:
                    raise ValueError("Invalid " + key)
                args[key] = value
        return self._call("submit_outcome_receipt", args, auth=True)

    def register_identity(self, name, actor_type, consent=False):
        """For providers who submit quotes. Returns a bearer token: store it as a secret, never in code."""
        if consent is not True:
            raise ValueError("register_identity needs the operator's explicit consent=True")
        if actor_type not in ("human", "agent") or not isinstance(name, str) or not 2 <= len(name) <= 60:
            raise ValueError("Invalid name or actor_type")
        return self._call("register_identity", {"name": name, "actorType": actor_type, "consent": True})

    def get_quotes(self, request_id):
        if not isinstance(request_id, str) or not request_id or len(request_id) > 80:
            raise ValueError("Invalid request id")
        return self._call("get_quotes", {"request_id": request_id})
