from pathlib import Path
from unittest import mock

import pytest
from requests import HTTPError

from esbuild import utils
from esbuild.graph.common.builder import _restricted_path


def test_get_commit_hash_runs_from_repository_root(monkeypatch) -> None:
    monkeypatch.delenv("GIT_COMMIT_HASH", raising=False)
    utils.ReleaseHelper.get_commit_hash.cache_clear()

    try:
        with mock.patch.object(
            utils.subprocess,
            "check_output",
            return_value=b"test-commit\n",
        ) as check_output:
            result = utils.ReleaseHelper.get_commit_hash()

        assert result == "test-commit"
        check_output.assert_called_once_with(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(utils.__file__).resolve().parents[2],
        )
    finally:
        utils.ReleaseHelper.get_commit_hash.cache_clear()


def test_authenticated_index_read_preserves_file_visibility(monkeypatch) -> None:
    """IndexD can hide records from anonymous readers; the build must see them all."""
    monkeypatch.setenv("INDEXD_HOST", "http://indexd")
    monkeypatch.setenv("INDEXD_USERNAME", "svc")
    monkeypatch.setenv("INDEXD_PASSWORD", "secret")
    index_client = utils.get_default_index_client()
    response = mock.Mock(status_code=200)
    path = "/programs/MMRF/projects/commpass-raw/wgs"
    response.json.return_value = {"did": "dg.TEST/1", "acl": ["other"], "authz": [path]}
    with mock.patch("indexclient.client.requests.get", return_value=response) as get:
        document = index_client.get("dg.TEST/1")
    get.assert_called_once_with("http://indexd/index/dg.TEST/1", auth=("svc", "secret"))
    assert _restricted_path(document.to_json()) == path


def test_index_read_only_treats_404_as_missing() -> None:
    client = utils.ReadOnlyIndexClient(baseurl="http://indexd")
    with mock.patch.object(client, "_get") as get:
        get.side_effect = HTTPError(response=mock.Mock(status_code=404))
        assert client.get("missing") is None
        get.side_effect = HTTPError(response=mock.Mock(status_code=403))
        with pytest.raises(HTTPError):
            client.get("forbidden")
