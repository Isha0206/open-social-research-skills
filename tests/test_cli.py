import json
from pathlib import Path

import pytest

from socialfetch import cli
from socialfetch.backends import instagram
from socialfetch.errors import NotFound, RateLimited, SocialFetchError

EXAMPLE = str(Path(__file__).parents[1] / "examples" / "criteria.example.toml")


@pytest.fixture
def fake_instagram(monkeypatch, ig_bundle):
    calls = []

    def fetch(handle, *, http, posts, session_user=None):
        calls.append(handle)
        if handle == "missing.account":
            raise NotFound("Instagram profile @missing.account not found.")
        if handle == "broken.account":
            raise SocialFetchError("instaloader: Fetching Post metadata failed.")
        if handle == "throttled.account":
            raise RateLimited("Instagram throttled anonymous access (HTTP 401).", hint="wait")
        b = type(ig_bundle)(ig_bundle.profile, list(ig_bundle.posts), ig_bundle.source)
        b.profile = type(ig_bundle.profile)(**{**ig_bundle.profile.__dict__, "handle": handle})
        b.posts = b.posts[:posts]
        return b

    monkeypatch.setattr(instagram, "fetch_profile", fetch)
    return calls


def run(capsys, *argv):
    code = cli.main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


def test_profile_with_criteria(capsys, fake_instagram):
    code, out, _ = run(capsys, "instagram", "profile", "@example.bergfamilie", "--criteria", EXAMPLE)
    data = json.loads(out)
    assert code == 0
    assert list(data)[:3] == ["profile", "fit", "metrics"], "fit is near the top for quick reading"
    assert data["fit"]["tier"] == "A"
    assert len(data["posts"]) == 12
    assert data["meta"]["source"] == "instagram:web_profile_info"


def test_profile_is_cached(capsys, fake_instagram):
    run(capsys, "instagram", "profile", "example.bergfamilie", "--summary")
    _, out, _ = run(capsys, "instagram", "profile", "example.bergfamilie", "--summary")
    assert fake_instagram == ["example.bergfamilie"], "second call served from cache"
    assert "served from local cache" in json.loads(out)["meta"]["notes"]
    run(capsys, "--cache", "refresh", "instagram", "profile", "example.bergfamilie", "--summary")
    assert len(fake_instagram) == 2


def test_output_file_and_summary(capsys, fake_instagram, tmp_path):
    target = tmp_path / "out" / "lena.json"
    code, out, _ = run(capsys, "-o", str(target), "instagram", "profile", "example.bergfamilie")
    summary = json.loads(out)
    assert code == 0 and summary["saved_to"] == str(target)
    assert "posts" not in summary and summary["top_outliers"]
    assert len(json.loads(target.read_text())["posts"]) == 12


def test_errors_go_to_stderr_with_exit_codes(capsys, fake_instagram):
    code, out, err = run(capsys, "instagram", "profile", "missing.account")
    assert code == 3 and out == ""
    assert json.loads(err)["error"] == "not_found"
    code, _, err = run(capsys, "instagram", "profile", "throttled.account")
    assert code == 4 and json.loads(err)["hint"] == "wait"


def test_network_command(capsys, fake_instagram):
    code, out, _ = run(capsys, "instagram", "network", "example.bergfamilie", "--limit", "2")
    data = json.loads(out)
    assert code == 0 and [c["handle"] for c in data["candidates"]] == [
        "example.wanderpapa",
        "example.outdoorbrand",
    ]


def test_batch_stops_when_blocked_and_resumes(capsys, fake_instagram, tmp_path):
    handles = tmp_path / "handles.txt"
    handles.write_text(
        "# test list\n@creator.one\nmissing.account\nhttps://www.instagram.com/throttled.account/\n"
        "creator.four\ncreator.one\n",
        encoding="utf-8",
    )
    prefix = tmp_path / "run" / "screen"
    code, out, err = run(
        capsys, "batch", "instagram", str(handles), "--out", str(prefix), "--criteria", EXAMPLE
    )
    summary = json.loads(out)
    assert code == 4 and summary["stopped_early_at"] == "throttled.account"
    assert summary["fetched_now"] == 1 and summary["errors"][0]["handle"] == "missing.account"
    assert "creator.four" not in fake_instagram
    assert "rate_limited" in err

    fake_instagram.clear()
    code, out, _ = run(
        capsys, "batch", "instagram", str(handles), "--out", str(prefix), "--criteria", EXAMPLE
    )
    assert code == 4 and fake_instagram == ["throttled.account"], "done and not-found handles are skipped"

    lines = prefix.with_suffix(".jsonl").read_text().splitlines()
    assert len(lines) == 2
    csv_text = prefix.with_suffix(".csv").read_text(encoding="utf-8-sig")
    assert "creator.one" in csv_text and "not_found" in csv_text


def test_batch_skips_one_broken_profile_and_still_writes_csv(capsys, fake_instagram, tmp_path):
    handles = tmp_path / "handles.txt"
    handles.write_text("creator.one\nbroken.account\ncreator.three\n", encoding="utf-8")
    prefix = tmp_path / "screen"
    code, out, err = run(capsys, "batch", "instagram", str(handles), "--out", str(prefix))
    summary = json.loads(out)
    assert code == 0 and summary["fetched_now"] == 2
    assert summary["errors"] == [
        {"platform": "instagram", "handle": "broken.account", "error": "error",
         "message": "instaloader: Fetching Post metadata failed."}
    ]
    assert "skipped" in err
    assert len(prefix.with_suffix(".jsonl").read_text().splitlines()) == 2, "broken one is retried next run"
    assert "creator.three" in prefix.with_suffix(".csv").read_text(encoding="utf-8-sig")


def test_batch_csv_keeps_one_row_per_handle(capsys, fake_instagram, tmp_path):
    """Duplicate records left by older versions collapse to the newest in the CSV."""
    prefix = tmp_path / "screen"
    jsonl = prefix.with_suffix(".jsonl")
    jsonl.write_text(
        '{"platform": "instagram", "profile": {"handle": "creator.one", "followers": 1}}\n'
        '{"platform": "instagram", "profile": {"handle": "creator.one", "followers": 2}}\n',
        encoding="utf-8",
    )
    handles = tmp_path / "h.txt"
    handles.write_text("creator.one\n", encoding="utf-8")
    code, _, _ = run(capsys, "batch", "instagram", str(handles), "--out", str(prefix))
    assert code == 0 and fake_instagram == []
    rows = prefix.with_suffix(".csv").read_text(encoding="utf-8-sig").splitlines()
    assert len(rows) == 2 and ",2," in rows[1]


def test_analyze_hand_written_json(capsys, tmp_path):
    f = tmp_path / "manual.json"
    f.write_text(
        json.dumps(
            {
                "profile": {
                    "platform": "instagram",
                    "handle": "seen.in.browser",
                    "followers": 12000,
                    "bio": "Mami in Bern 🇨🇭",
                },
                "posts": [
                    {"likes": 400, "comments": 20, "caption": "Hüt isch es schön gsi"},
                    {"likes": 380, "comments": 31, "caption": "Werbung mit Code BERN10"},
                ],
            }
        ),
        encoding="utf-8",
    )
    code, out, _ = run(capsys, "analyze", str(f), "--criteria", EXAMPLE, "--summary")
    data = json.loads(out)
    assert code == 0 and data["signals"]["geo"]["best"] == "CH"
    assert data["metrics"]["engagement_rate_median"] == round(((420 + 411) / 2) / 12000, 4)
    assert data["signals"]["discount_codes"] == ["BERN10"]


def test_doctor(capsys):
    code, out, _ = run(capsys, "doctor")
    data = json.loads(out)
    assert code == 0 and "instaloader" in data["optional"] and data["meta_access_token_set"] is False


def test_config_errors(capsys, tmp_path):
    code, _, err = run(capsys, "batch", "instagram", str(tmp_path / "nope.txt"))
    assert code == 2 and json.loads(err)["error"] == "config_error"
