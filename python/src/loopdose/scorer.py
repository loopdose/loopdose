"""The open verifier as a code scorer for evaluation tools.

    from loopdose.scorer import contract_scorer
    score = contract_scorer(contract)

    # Braintrust (Eval scores=[...] or a code scorer): gets output and expected
    score(output={"total": 10}, expected={"total": 10})   # {"name": ..., "score": 1, ...}

    # Langfuse experiments (evaluators=[...]) pass expected_output instead of expected;
    # wrap the dict in langfuse.Evaluation(name=r["name"], value=r["value"], comment=r["comment"])

The score is 1 when every field of the contract matches under field_match and
0 otherwise, with the same rule as verify_run, the server and the npm package.
Fields missing from the output count as wrong. Nothing leaves your machine.
"""
from .trace import evaluation_name
from .verify import ContractError, validate_contract, verify_run


def contract_scorer(contract):
    c = validate_contract(contract)
    name = evaluation_name(c)
    fields = [f["name"] for f in c["acceptance"]["fields"]]

    def score(output=None, expected=None, expected_output=None, **_ignored):
        ref = expected if expected is not None else expected_output
        if not isinstance(output, dict) or not isinstance(ref, dict):
            raise ContractError("output and expected must be dicts of contract fields")
        v = verify_run(c, [{"id": "1", "output": output, "reference": ref}])
        item = v["items"][0]
        wrong = [f for f in fields if not item["fields"].get(f)]
        s = 1 if v["accepted"] == 1 else 0
        return {"name": name, "score": s, "value": s,
                "comment": "all fields match" if s else "wrong: " + ", ".join(wrong),
                "metadata": {"verifier": "field_match", "wrong_fields": wrong}}

    score.__name__ = name.replace(".", "_")
    return score
