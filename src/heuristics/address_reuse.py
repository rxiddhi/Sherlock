#Detect exact script/address reuse within a transaction.

def analyze(tx: dict, prevouts: list[dict]) -> dict:
    if tx.get("is_coinbase"):
        return {"detected": False}
    input_ids = {prevout.get("address_id") for prevout in prevouts if prevout.get("address_id")}
    output_ids = {output.get("address_id") for output in tx["outputs"] if output.get("address_id")}
    reused = sorted(input_ids & output_ids)
    if not reused:
        return {"detected": False}
    return {"detected": True, "reuse_count": len(reused), "reused_addresses": reused[:10]}
