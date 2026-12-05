import pytest
from fastapi.testclient import TestClient

from Backend.Api.app import create_app
from version import __version__

from .conftest import make_pdf


@pytest.fixture()
def client(runtime):
    return TestClient(create_app(runtime=runtime, dist=runtime.config.root / "nowhere"))


@pytest.fixture()
def empty_client(empty_runtime):
    return TestClient(create_app(runtime=empty_runtime, dist=empty_runtime.config.root / "nowhere"))


def test_status(client):
    body = client.get("/api/status").json()
    assert body["version"] == __version__ and body["provider"] == "local" and body["documents"] == 6
    assert body["samples_loaded"] is True and body["settings"]["top_k"] == 4
    assert "api_key" not in str(body).lower()


def test_upload_text_and_pdf_with_a_bad_file_and_a_duplicate(empty_client):
    files = [
        ("files", ("bees.md", b"# Bees\n\nBees make honey in the summer.", "text/markdown")),
        ("files", ("book.pdf", make_pdf(["Hello from a PDF page"]), "application/pdf")),
        ("files", ("photo.png", b"x", "image/png")),
        ("files", ("empty.txt", b"", "text/plain")),
    ]
    body = empty_client.post("/api/documents", files=files).json()
    assert [d["name"] for d in body["added"]] == ["bees.md", "book.pdf"] and body["added"][1]["kind"] == "pdf"
    assert {e["name"] for e in body["errors"]} == {"photo.png", "empty.txt"}
    again = empty_client.post("/api/documents", files=[("files", ("bees-copy.md", b"# Bees\n\nBees make honey in the summer.", "text/plain"))]).json()
    assert again["duplicates"] == ["bees.md"] and again["added"] == []
    assert len(empty_client.get("/api/documents").json()) == 2


def test_ask_with_sources(client):
    body = client.post("/api/ask", json={"question": "How many weeks of parental leave are there?"}).json()
    assert "16 weeks" in body["answer"] and body["verified"] and not body["refused"]
    first = next(s for s in body["sources"] if s["cited"])
    assert first["document"] == "Northwind-Leave-Policy.md" and first["section"] == "Parental leave"


def test_ask_refusal_tool_and_history(client):
    refused = client.post("/api/ask", json={"question": "What is the capital of France?"}).json()
    assert refused["refused"] and refused["sources"] == []
    assert client.post("/api/ask", json={"question": "What is 6 * 7?"}).json()["tool"] == "calculator"
    ok = client.post("/api/ask", json={"question": "How long is the warranty on the coffee machine?", "top_k": 2,
                                       "history": [{"question": "hi", "answer": "hello"}]})
    assert ok.status_code == 200 and len(ok.json()["sources"]) <= 2


@pytest.mark.parametrize("payload", [{"question": ""}, {"question": "x" * 1600}, {"question": "ok", "top_k": 99}, {}])
def test_ask_validates_input(client, payload):
    assert client.post("/api/ask", json=payload).status_code == 422


def test_search_endpoint(client):
    hits = client.get("/api/search", params={"q": "tyre pressure road bike", "k": 2}).json()
    assert len(hits) == 2 and hits[0]["document"] == "Trailhead-Bike-Maintenance.md" and {"dense", "lexical"} <= hits[0].keys()
    assert client.get("/api/search", params={"q": ""}).status_code == 422


def test_chunks_remove_and_clear(client):
    docs = client.get("/api/documents").json()
    first = docs[0]
    chunks = client.get(f"/api/documents/{first['id']}/chunks").json()
    assert chunks["document"]["name"] == first["name"] and len(chunks["chunks"]) == first["chunks"]
    assert client.delete(f"/api/documents/{first['id']}").json() == {"removed": first["id"]}
    assert client.delete(f"/api/documents/{first['id']}").status_code == 404
    assert client.get("/api/documents/999/chunks").status_code == 404
    assert client.delete("/api/documents", params={"samples_only": True}).json()["removed"] == 5
    assert client.get("/api/documents").json() == []


def test_samples_endpoint_is_repeatable(empty_client):
    assert len(empty_client.post("/api/documents/samples").json()["added"]) == 6
    assert empty_client.post("/api/documents/samples").json()["added"] == []


def test_quality_checks_endpoint(client):
    assert client.get("/api/evals").json()["passed"] is None
    report = client.post("/api/evals").json()
    assert report["passed"] is True and report["metrics"]["core_pass_rate"] >= 0.95 and len(report["results"]) > 30
    assert client.get("/api/evals").json()["metrics"] == report["metrics"]
    assert len(client.get("/api/documents").json()) == 6  # the check used its own library


def test_provider_failure_is_a_502(runtime):
    from Backend.Rag.assistant import Assistant
    from Backend.Rag.generation import ProviderError

    class Down:
        name = "fake"

        def generate(self, *args, **kwargs):
            raise ProviderError("fake: cannot reach the service.")

    runtime.assistant = Assistant(runtime.library, Down(), runtime.config)
    response = TestClient(create_app(runtime=runtime, dist=runtime.config.root / "nowhere")).post(
        "/api/ask", json={"question": "How long is the warranty on the coffee machine?"})
    assert response.status_code == 502 and "cannot reach" in response.json()["detail"]


def test_interface_is_served_with_a_fallback_and_no_path_escape(runtime, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    (dist / "assets" / "a.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("secret")
    client = TestClient(create_app(runtime=runtime, dist=dist))
    assert "app" in client.get("/library").text and client.get("/assets/a.js").status_code == 200
    assert client.get("/api/nothing").status_code == 404
    assert "secret" not in client.get("/..%2Fsecret.txt").text and "secret" not in client.get("/../secret.txt").text
