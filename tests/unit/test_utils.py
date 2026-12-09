from pathlib import Path
from unittest import mock

from esbuild import utils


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


def test_default_index_client_reads_with_the_configured_credentials(monkeypatch) -> None:
    """IndexD can hide records from anonymous readers; the build must see them all."""
    monkeypatch.setenv("INDEXD_HOST", "http://indexd")
    monkeypatch.setenv("INDEXD_USERNAME", "svc")
    monkeypatch.setenv("INDEXD_PASSWORD", "secret")
    index_client = utils.get_default_index_client()
    response = mock.Mock(status_code=200)
    response.json.return_value = {"did": "dg.TEST/1", "rev": "r", "size": 1, "hashes": {}}
    with mock.patch("indexclient.client.requests") as requests:
        requests.get.return_value = response
        requests.post.return_value = mock.Mock(status_code=200, json=lambda: [])
        index_client.get("dg.TEST/1")
        index_client.bulk_request(["dg.TEST/1"])
    assert requests.get.call_args.kwargs["auth"] == ("svc", "secret")
    assert requests.post.call_args.kwargs["auth"] == ("svc", "secret")
