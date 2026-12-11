from app.scraper.scraper import canonicalize_url, extract_document

def test_url_canonicalization():
    assert canonicalize_url("https://example.com/docs/service/#section") == "https://example.com/docs/service"
    assert canonicalize_url("https://example.com/docs/service/") == "https://example.com/docs/service"

def test_extract_document_strips_clutter_and_keeps_alerts_and_code():
    html = """
    <html><body>
      <main>
        <div class="pageinfo k8s-deprecation-warning"><h3>Old version</h3><p>Banner</p></div>
        <h1>Pods</h1>
        <p>A Pod is the smallest deployable unit.</p>
        <div class="alert alert-info">
          <h4 class="alert-heading">Note:</h4>
          Requires a container <code>runtime</code>.
          <pre>apiVersion: v1\nkind: Pod\n</pre>
        </div>
        <div id="pre-footer"><h2 id="feedback">Feedback</h2><p>Was this page helpful?</p></div>
      </main>
    </body></html>
    """
    doc = extract_document(html, "https://example.com/pods")
    assert doc["title"] == "Pods"
    assert [s["heading"] for s in doc["sections"]] == ["Pods"]
    blocks = doc["sections"][0]["blocks"]
    assert blocks[0] == {"type": "text", "text": "A Pod is the smallest deployable unit."}
    assert blocks[1]["type"] == "note"
    assert "Requires a container runtime" in blocks[1]["text"]
    assert blocks[2] == {"type": "code", "text": "apiVersion: v1\nkind: Pod\n"}
