#Change output detection.


def is_round_amount(value: int) -> bool:
    return value > 0 and value % 100_000 == 0


def analyze(tx: dict, prevouts: list[dict]) -> dict:
    if tx.get("is_coinbase"):
        return {"detected": False}

    outputs = [output for output in tx["outputs"] if output["script_type"] != "op_return"]
    if len(outputs) < 2:
        return {"detected": False}

    input_types = {prevout.get("script_type") for prevout in prevouts if prevout.get("script_type") not in {None, "unknown"}}
    matching = [output for output in outputs if output["script_type"] in input_types]
    non_matching = [output for output in outputs if output["script_type"] not in input_types]

    if len(matching) == 1 and non_matching:
        return {
            "detected": True,
            "likely_change_index": matching[0]["index"],
            "method": "script_type_match",
            "confidence": "high",
        }

    round_outputs = [output for output in outputs if is_round_amount(output["value"])]
    non_round = [output for output in outputs if not is_round_amount(output["value"])]
    if round_outputs and len(non_round) == 1:
        return {
            "detected": True,
            "likely_change_index": non_round[0]["index"],
            "method": "round_number",
            "confidence": "medium",
        }

    if len(outputs) == 2:
        chosen = max(outputs, key=lambda output: output["value"])
        return {
            "detected": True,
            "likely_change_index": chosen["index"],
            "method": "value_analysis",
            "confidence": "low",
        }

    return {"detected": False}
