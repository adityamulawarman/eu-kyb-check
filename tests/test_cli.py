"""Unit tests for eu-kyb-check offline validators and cloud CLI bridge."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from eu_kyb_check.cli import main
from eu_kyb_check.validators import check_identifier


@pytest.mark.parametrize(
    ("raw", "hint", "expected_valid", "expected_kind"),
    [
        ("552081317", "FR", True, "fr_siren"),
        ("552081318", "FR", False, "fr_siren"),
        ("55208131766522", None, True, "fr_siret"),
        ("35600000000051", None, True, "fr_siret"),  # La Poste mod-5 exception
        ("923609016", "NO", True, "no_orgnr"),
        ("NO923609016MVA", None, True, "no_orgnr"),
        ("923609017", "NO", False, "no_orgnr"),
        ("27082440", "CZ", True, "cz_ico"),
        ("27082441", "CZ", False, "cz_ico"),
        ("2138002P5RNKC5W2JZ46", None, True, "lei"),
        ("2138002P5RNKC5W2JZ47", None, False, "lei"),
        ("FR40303265045", None, True, "eu_vat"),
        ("FR04552081317", None, False, "eu_vat"),
        ("GB123456789", None, False, "eu_vat"),
        ("GR123456789", None, True, "eu_vat"),
        ("00445790", "GB", True, "uk_crn"),
    ],
)
def test_offline_checksums(
    raw: str, hint: str | None, expected_valid: bool, expected_kind: str
) -> None:
    res = check_identifier(raw, country_hint=hint)
    assert res.valid is expected_valid
    assert res.kind == expected_kind


def test_cli_offline_json_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    rc_ok = main(["552081317", "923609016", "--json"])
    assert rc_ok == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data) == 2 and all(d["valid"] for d in data)

    rc_fail = main(["552081318", "--country", "FR"])
    assert rc_fail == 1


def test_cli_lookup_and_new_companies_mocked(capsys: pytest.CaptureFixture[str]) -> None:
    sample = [{"entityId": "FR:SIREN:552081317", "status": "ACTIVE"}]
    with patch("eu_kyb_check.cli.call_apify_actor", return_value=sample) as mock_call:
        rc = main(["--lookup", "552081317", "552081318", "--country", "FR", "--token", "tok"])
        assert rc == 0
        payload = mock_call.call_args.args[0]
        assert payload["queries"] == ["552081317"]  # invalid rejected locally
        out = json.loads(capsys.readouterr().out)
        assert len(out) == 2 and out[1]["status"] == "INVALID_CHECKSUM"

    with patch("eu_kyb_check.cli.call_apify_actor", return_value=sample) as mock_call:
        rc = main(["--new-companies", "--countries", "NO", "--days", "7", "--token", "tok"])
        assert rc == 0
        assert mock_call.call_args.args[0]["mode"] == "new_incorporations"


def test_cli_missing_token_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("APIFY_TOKEN", raising=False)
    with pytest.raises(SystemExit) as exc:
        main(["--lookup", "552081317"])
    assert exc.value.code == 2
    assert "APIFY_TOKEN" in capsys.readouterr().err
