import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pytest

from ledger import embeddings
from ledger.config import LedgerConfig, reset_config, set_config


@pytest.fixture
def server(tmp_path):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(payload)
            if payload["model"] == "missing":
                self.send_error(404)
                return
            response = json.dumps({"embeddings": [[3, 4]] * len(payload["input"])}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(response)

        def log_message(self, *args):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    set_config(LedgerConfig(ledger_root=tmp_path, ledger_notes_dir=tmp_path / "notes",
                            embed_ollama_host=f"http://127.0.0.1:{http.server_port}"))
    embeddings._OLLAMA_UNAVAILABLE = False
    try:
        yield requests
    finally:
        http.shutdown()
        thread.join()
        http.server_close()
        embeddings._OLLAMA_UNAVAILABLE = False
        reset_config()


def test_ollama_batch_and_shared_index(server):
    vectors = embeddings.embed_texts(["a", "b", "c"], "ollama", "BAAI/bge-m3", batch_size=2)
    np.testing.assert_allclose(vectors, [[.6, .8]] * 3)
    assert [r["input"] for r in server] == [["a", "b"], ["c"]]
    assert server[0]["model"] == "bge-m3"
    assert server[0]["keep_alive"] == "30m"
    assert server[0]["truncate"] is True
    # Short calls share yaams' 512 window (Ollama reloads on a num_ctx change);
    # a call with any long text gets the local encoder's full 8192 for every
    # batch, or the model reloads mid-build and long notes drift.
    assert server[0]["options"] == {"num_ctx": 512, "num_batch": 512}
    server.clear()
    embeddings.embed_texts(["short", "x" * 501, "y"], "ollama", "BAAI/bge-m3", batch_size=1)
    assert [r["options"]["num_ctx"] for r in server] == [8192, 8192, 8192]
    assert embeddings.semantic_dir("ledger", "ollama", "BAAI/bge-m3") == embeddings.semantic_dir(
        "ledger", "local", "BAAI/bge-m3")


def test_ollama_missing_model_falls_back_once(server, monkeypatch, capsys):
    monkeypatch.setattr(embeddings, "_local_embed_texts", lambda texts, model, **kwargs: np.array([[1., 0.]]))
    for _ in range(2):
        np.testing.assert_array_equal(embeddings.embed_texts(["a"], "ollama", "missing"), [[1., 0.]])
    assert len(server) == 1
    assert capsys.readouterr().err.count("falling back") == 1
