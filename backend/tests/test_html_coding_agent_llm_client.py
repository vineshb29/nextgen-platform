from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from app.services import html_coding_agent as hca


def test_constructor_does_not_create_direct_azure_client(monkeypatch):
    monkeypatch.setattr(
        hca.llm_client,
        "_ensure_client",
        lambda: (_ for _ in ()).throw(AssertionError("direct Azure client should not be created")),
        raising=False,
    )

    agent = hca.HTMLCodingAgent(api_key="legacy-key")

    assert not hasattr(agent, "client")
    assert not hasattr(agent, "deployment_name")


def test_template_selection_uses_long_generation(monkeypatch):
    calls = []

    def fake_chat_for_purpose(**kwargs):
        calls.append(kwargs)
        return "3"

    monkeypatch.setattr(hca.llm_client, "chat_for_purpose", fake_chat_for_purpose)

    agent = hca.HTMLCodingAgent()
    selected = agent._select_best_template(
        {
            "title": "Strategic priorities",
            "content": "Three focus areas for leadership.",
            "bullets": ["Risk", "Data", "Execution"],
            "type": "content",
        }
    )

    assert selected == 3
    assert calls[0]["purpose"] == "long_generation"
    assert calls[0]["temperature"] == 0.1
    assert calls[0]["max_tokens"] == 100


def test_placeholder_mapping_uses_fast_json_and_preserves_mapping_shape(monkeypatch):
    calls = []

    def fake_chat_for_purpose(**kwargs):
        calls.append(kwargs)
        return '{"TITLE HERE": "Mapped title", "SECTION HEADING": ["One", "Two"]}'

    monkeypatch.setattr(hca.llm_client, "chat_for_purpose", fake_chat_for_purpose)

    agent = hca.HTMLCodingAgent()
    mapping = agent._map_content_to_placeholders(
        {"slide_number": 7, "title": "Original title", "bullets": ["One", "Two"]},
        ["TITLE HERE", "SECTION HEADING"],
        "[TITLE HERE][SECTION HEADING][SECTION HEADING][SLIDE NUMBER]",
    )

    assert mapping["TITLE HERE"] == "Mapped title"
    assert mapping["SECTION HEADING"] == ["One", "Two"]
    assert mapping["SLIDE NUMBER"] == "7"
    assert calls[0]["purpose"] == "fast_json"
    assert calls[0]["json_mode"] is True
    assert calls[0]["temperature"] == 0.1
    assert calls[0]["max_tokens"] == 16000


def test_placeholder_mapping_falls_back_when_llm_client_raises(monkeypatch):
    def fake_chat_for_purpose(**kwargs):
        raise RuntimeError("llm unavailable")

    monkeypatch.setattr(hca.llm_client, "chat_for_purpose", fake_chat_for_purpose)

    agent = hca.HTMLCodingAgent()
    mapping = agent._map_content_to_placeholders(
        {
            "slide_number": 2,
            "title": "Fallback title",
            "content": "Fallback content",
            "additional_data": {"client_name": "Client Co"},
        },
        ["TITLE HERE", "CLIENT NAME"],
        "[TITLE HERE][CLIENT NAME][SLIDE NUMBER]",
    )

    assert mapping["TITLE HERE"] == "Fallback title"
    assert mapping["CLIENT NAME"] == "Client Co"
    assert mapping["SLIDE NUMBER"] == "2"


def test_generate_slide_html_preserves_output_shape(monkeypatch):
    def fake_chat_for_purpose(**kwargs):
        assert kwargs["purpose"] == "fast_json"
        return '{"TITLE HERE": "Generated title"}'

    monkeypatch.setattr(hca.llm_client, "chat_for_purpose", fake_chat_for_purpose)

    agent = hca.HTMLCodingAgent()
    monkeypatch.setattr(agent, "_load_template", lambda template_num: "<h1>[TITLE HERE]</h1><span>[SLIDE NUMBER]</span>")
    monkeypatch.setattr(
        agent.catalog,
        "get_template",
        lambda template_num: {
            "name": "Unit Test Template",
            "placeholders": ["TITLE HERE", "SLIDE NUMBER"],
        },
    )

    def fake_fill_template(template_num, replacements, output_path=None):
        html = "<h1>{}</h1><span>{}</span>".format(
            replacements["TITLE HERE"],
            replacements.get("SLIDE NUMBER", "[SLIDE NUMBER]"),
        )
        if output_path:
            Path(output_path).write_text(html, encoding="utf-8")
        return html

    monkeypatch.setattr(agent.filler, "fill_template", fake_fill_template)

    output_dir = Path("tests") / ".html_agent_tmp" / uuid.uuid4().hex
    try:
        result = agent.generate_slide_html(
            {"slide_number": 4, "title": "Slide title", "type": "content"},
            template_num=3,
            output_dir=str(output_dir),
        )

        assert set(result) == {
            "html",
            "html_path",
            "template_used",
            "template_name",
            "placeholders_filled",
            "mapping",
        }
        assert result["html"] == "<h1>Generated title</h1><span>4</span>"
        assert result["template_used"] == 3
        assert result["template_name"] == "Unit Test Template"
        assert result["placeholders_filled"] == 2
        assert Path(result["html_path"]).exists()
    finally:
        shutil.rmtree(output_dir.parent, ignore_errors=True)


def test_presentation_generation_dedupes_identical_placeholder_prompts(monkeypatch):
    calls = []

    def fake_chat_for_purpose(**kwargs):
        calls.append(kwargs)
        return '{"TITLE HERE": "Cached title"}'

    monkeypatch.setattr(hca.llm_client, "chat_for_purpose", fake_chat_for_purpose)

    agent = hca.HTMLCodingAgent()
    monkeypatch.setattr(agent, "_load_template", lambda template_num: "<h1>[TITLE HERE]</h1>")
    monkeypatch.setattr(agent.catalog, "get_best_template_for_content", lambda slide_data: 3)
    monkeypatch.setattr(
        agent.catalog,
        "get_template",
        lambda template_num: {"name": "Template", "placeholders": ["TITLE HERE"]},
    )
    monkeypatch.setattr(
        agent.filler,
        "fill_template",
        lambda template_num, replacements, output_path=None: f"<h1>{replacements['TITLE HERE']}</h1>",
    )

    slides = [
        {"title": "Duplicate", "content": "Same", "type": "content"},
        {"title": "Duplicate", "content": "Same", "type": "content"},
    ]

    results = agent.generate_presentation_html(slides, randomize_templates=False)

    assert [result["html"] for result in results] == ["<h1>Cached title</h1>", "<h1>Cached title</h1>"]
    assert len(calls) == 1
    assert calls[0]["purpose"] == "fast_json"
