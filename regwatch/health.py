def warnings(con, sources, zero_days=3):
    """Flag sources that errored on their last run or returned nothing for several runs."""
    out = []
    for s in sources:
        if s.get("enabled", True) is False:
            continue
        rows = con.execute("SELECT ok,found,error,run_at FROM runs WHERE source=? ORDER BY id DESC LIMIT ?",
                           (s["name"], zero_days)).fetchall()
        if not rows:
            continue
        if not rows[0]["ok"]:
            out.append(f"{s['name']}: last run FAILED ({rows[0]['error'][:120]})")
        elif len(rows) == zero_days and all(r["found"] == 0 for r in rows):
            out.append(f"{s['name']}: 0 items for {zero_days} runs in a row. Selector or layout probably changed.")
    return out
