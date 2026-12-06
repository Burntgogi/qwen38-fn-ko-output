"""Tests for legacy ko_output_policy backward compatibility, dual headers, and Qwen 3.8 FN release.py."""
from __future__ import annotations
import json
from pathlib import Path
import pytest

from qwen38_lang_policy import PROFILES, resolve_language_plan, patch_strata
import release as rel_mod


def test_legacy_ko_output_policy_modes():
    ko_msg = [{"role": "user", "content": "한국어로 아홉 시에 대해 설명해줘."}]
    en_msg = [{"role": "user", "content": "Explain why GPU cache locality matters in English."}]

    p_off = resolve_language_plan({"ko_output_policy": "off"}, ko_msg, operator_enabled=True, engine_certified=True)
    assert p_off.mode == "off"
    assert p_off.header_value == "off"
    assert p_off.legacy_ko_header == "off"

    p_on = resolve_language_plan({"ko_output_policy": "on"}, en_msg, operator_enabled=True, engine_certified=True)
    assert p_on.mode == "strict"
    assert p_on.profile == "ko"
    assert p_on.header_value == "strict;profile=ko"
    assert p_on.legacy_ko_header == "on"

    p_auto_ko = resolve_language_plan({"ko_output_policy": "auto"}, ko_msg, operator_enabled=True, engine_certified=True)
    assert p_auto_ko.profile == "ko"
    assert p_auto_ko.legacy_ko_header == "on"

    p_auto_en = resolve_language_plan({"ko_output_policy": "auto"}, en_msg, operator_enabled=True, engine_certified=True)
    assert p_auto_en.profile == "en"
    assert p_auto_en.header_value == "strict;profile=en"
    assert p_auto_en.legacy_ko_header == "on;profile=en"


def test_legacy_ko_output_policy_errors():
    msg = [{"role": "user", "content": "한국어 테스트"}]
    with pytest.raises(ValueError, match="invalid ko_output_policy"):
        resolve_language_plan({"ko_output_policy": "strict"}, msg, operator_enabled=True, engine_certified=True)
    with pytest.raises(ValueError, match="cannot specify both"):
        resolve_language_plan(
            {"ko_output_policy": "on", "language_policy": {"mode": "auto"}},
            msg,
            operator_enabled=True,
            engine_certified=True,
        )
    with pytest.raises(ValueError, match="operator disabled"):
        resolve_language_plan({"ko_output_policy": "on"}, msg, operator_enabled=False, engine_certified=True)


def test_server_patch_contains_legacy_env_and_header():
    stub_server = (
        "from serve import logit_bias as bias_api  # noqa: E402\n"
        "class S:\n"
        "    def k(self, sampling):\n"
        '        keys = ""\n'
        '        return keys + StrataEngine.projection_key(sampling) + bias_api.engine_key(sampling.get("logit_bias"))\n'
        "    def prep(self, req, messages, tools, kwargs):\n"
        "        # Cached tool images are references in browser history, never arbitrary file paths or huge base64 strings.\n"
        "        return kwargs\n"
        "    def run(self, ids, thinking, tools, max_new, sampling, cancel, force, declared_only, deferred):\n"
        "        if True:\n"
        "            yield from self._run(ids, thinking, tools, max_new, sampling, cancel, force, declared_only, deferred)\n"
        "    class H:\n"
        "        def end_headers(self):\n"
        "            # HTTP/1.0 without keep-alive:\n"
        "            pass\n"
        "        def ep(self, req, messages, tools, max_new, thinking, ids):\n"
        '            _debug_req("openai", req, messages, tools, max_new, thinking, len(ids))\n'
        '            _debug_req("responses", req, messages, tools, max_new, thinking, len(ids))\n'
        '            _debug_req("anthropic", req, messages, tools, max_new, thinking, len(ids))\n'
    )
    out = patch_strata(Path("."), server_only_text=stub_server)["terminal/serve/server.py"]
    assert "from qwen38_lang_policy import resolve_language_plan, VisibleStreamGuard" in out
    assert 'os.environ.get("STRATA_KO_POLICY_STATE")' in out
    assert 'self.send_header("X-Strata-Lang-Policy", lp_hdr)' in out
    assert 'self.send_header("X-Strata-Ko-Policy", ko_hdr)' in out


def test_release_load_qwen38_pack_vocab(tmp_path: Path):
    tok_dir = tmp_path / "tokenizer"
    tok_dir.mkdir()
    vocab = {"a": 0, "<|endoftext|>": 1, "<|im_end|>": 2, "<think>": 3, "</think>": 4}
    kinds = [1, 3, 3, 4, 4]
    (tok_dir / "vocab.json").write_text(json.dumps(vocab), encoding="utf-8")
    (tok_dir / "token_type.json").write_text(json.dumps(kinds), encoding="utf-8")
    pack = rel_mod.load_pack_vocab(tmp_path)
    assert len(pack.tokens) == 5
    assert set(pack.eos_ids) == {1, 2}
    assert pack.control_schema[3] == "<think>"
    assert len(rel_mod.DEFAULT_PROFILES) == len(PROFILES) == 15


def test_release_enable_disable_status(tmp_path: Path, capsys):
    (tmp_path / "runtime.json").write_text("{}", encoding="utf-8")
    (tmp_path / "policy-state").write_text("off\n", encoding="ascii")
    assert rel_mod.main(["status", "--runtime", str(tmp_path)]) == 0
    assert capsys.readouterr().out.strip() == "off"
    assert rel_mod.main(["enable", "--runtime", str(tmp_path)]) == 0
    assert capsys.readouterr().out.strip() == "auto"
    assert rel_mod.main(["disable", "--runtime", str(tmp_path)]) == 0
    assert capsys.readouterr().out.strip() == "off"
