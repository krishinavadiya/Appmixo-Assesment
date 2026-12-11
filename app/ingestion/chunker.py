def chunk_document(doc: dict, max_chars=1800, overlap_chars=150) -> list[dict]:
    chunks = []
    for section in doc["sections"]:
        heading = section["heading"]
        prefix = f"# {doc['title']}\n## {heading}\n"
        current = prefix
        def flush():
            nonlocal current
            if current[len(prefix):].strip():
                chunks.append({"text":current.strip(),"source_url":doc["url"],"page_title":doc["title"],
                               "heading":heading,"content_hash":doc.get("content_hash","")})
            current = prefix
        for block in section["blocks"]:
            kind, value = block["type"], block["text"]
            if kind == "code":
                rendered = "```\n" + value + ("" if value.endswith("\n") else "\n") + "```\n"
            elif kind == "note": rendered = "NOTE: " + value + "\n"
            else: rendered = value + "\n"
            # A code block is atomic, even when it exceeds max_chars.
            if kind == "code" and current != prefix and len(current)+len(rendered)>max_chars:
                flush()
            elif len(current)+len(rendered)>max_chars and current != prefix:
                previous = current
                flush()
                if overlap_chars: current += previous[-overlap_chars:] + "\n"
            current += rendered + "\n"
            if kind == "code" and len(current)>=max_chars: flush()
        flush()
    return chunks
