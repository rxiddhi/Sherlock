#Detect OP_RETURN outputs and try lightweight protocol labeling.

from __future__ import annotations


PROTOCOL_PREFIXES = {
    bytes.fromhex("6f6d6e69"): "omni_layer",
    bytes.fromhex("4f545301"): "opentimestamps",
    bytes.fromhex("4f41"): "open_assets",
    bytes.fromhex("69643a"): "did_identity",
}


def analyze(tx: dict, prevouts: list[dict]) -> dict:
    if tx.get("is_coinbase"):
        return {"detected": False}
    outputs = []
    for output in tx["outputs"]:
        if output["script_type"] != "op_return":
            continue
        script = output.get("script_pubkey", b"")
        payload = b""
        if len(script) > 1:
            if script[1] < 0x4C:
                payload = script[2 : 2 + script[1]]
            elif script[1] == 0x4C and len(script) > 2:
                payload = script[3 : 3 + script[2]]
            else:
                payload = script[2:]
        protocol = "unknown"
        for prefix, name in PROTOCOL_PREFIXES.items():
            if payload.startswith(prefix):
                protocol = name
                break
        outputs.append(
            {
                "index": output["index"],
                "protocol": protocol,
                "data_size": len(payload),
                "data_hex": payload[:40].hex(),
            }
        )
    if not outputs:
        return {"detected": False}
    return {"detected": True, "op_return_count": len(outputs), "outputs": outputs}
