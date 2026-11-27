"""The Desktop bundle uploads the same CSV through real multipart parsing without a file path."""

from copy import deepcopy
import json

from scripts.run_postman_tests import REPO_ROOT, desktop_collection


def test_desktop_bundle_uploads_sample_without_local_file_access(client):
    public = json.loads((REPO_ROOT / "docs/postman/online_banking.postman_collection.json").read_text(encoding="utf-8"))
    before = deepcopy(public)
    portable = desktop_collection(public)
    assert public == before  # Newman/public source keeps its normal file upload.
    items = [item for group in portable["item"] for item in group["item"]]
    assert len(items) == 109
    upload = next(item["request"] for item in items if item["name"].startswith("83 "))
    token = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@123"}).json()["access_token"]
    headers = {header["key"]: header["value"] for header in upload["header"]}
    headers["Authorization"] = "Bearer " + token
    response = client.post(upload["url"].removeprefix("{{base_url}}"),
                           headers=headers, content=upload["body"]["raw"].encode("utf-8"))
    assert response.status_code == 200
    result = response.json()
    assert result["dry_run"] is True and result["created"] == 0
    assert result["total_rows"] == result["valid_rows"] == 4
    assert all(row["status"] == "VALID" for row in result["rows"])
