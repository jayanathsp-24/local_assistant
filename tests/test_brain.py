"""Exercise model interaction with an in-memory llama_cpp replacement."""

import json
import sys
from unittest.mock import Mock

import pytest

import brain
import config


@pytest.fixture
def llama(monkeypatch):
    module = Mock()
    monkeypatch.setitem(sys.modules, "llama_cpp", module)
    brain._model.cache_clear()
    yield module.Llama
    brain._model.cache_clear()


def answer(llama, text):
    llama.return_value.create_chat_completion.return_value = {
        "choices": [{"message": {"content": text}}]
    }


def test_decide_uses_registered_schema_and_reuses_model(llama):
    choice = {"tool": "open_url", "args": {"url": "https://example.org"}}
    answer(llama, json.dumps(choice))
    assert brain.decide("Open example.org") == choice
    assert brain.decide("Open example.org again") == choice
    llama.assert_called_once_with(
        model_path=str(config.MODEL_PATH),
        n_ctx=config.N_CTX,
        n_batch=config.N_BATCH,
        n_threads=config.N_THREADS,
        use_mmap=config.USE_MMAP,
        use_mlock=config.USE_MLOCK,
        verbose=False,
    )
    options = llama.return_value.create_chat_completion.call_args.kwargs
    response_format = options["response_format"]
    assert response_format["type"] == "json_object"
    variants = response_format["schema"]["oneOf"]
    assert {v["properties"]["tool"]["const"] for v in variants} == {
        *brain.TOOLS,
        "chat",
    }


@pytest.mark.parametrize(
    "text",
    [
        "invalid",
        '{"tool":"other","args":{}}',
        '{"tool":"open_url","args":{}}',
        '{"tool":"disk_usage","args":{"option":"-x"}}',
    ],
)
def test_malformed_decision(llama, text):
    answer(llama, text)
    with pytest.raises(ValueError):
        brain.decide("disk usage")


def test_summary_has_no_tools_or_history(llama):
    answer(llama, "Eight gigabytes available.")
    assert (
        brain.summarize("space?", "disk_usage", "8G free")
        == "Eight gigabytes available."
    )
    options = llama.return_value.create_chat_completion.call_args.kwargs
    assert set(options) == {"messages", "temperature", "max_tokens"}
    system, data = options["messages"]
    assert system["role"] == "system"
    assert data["role"] == "user"
    assert json.loads(data["content"])["result"] == "8G free"


@pytest.mark.parametrize(
    "choice",
    [
        {"tool": "set_volume", "args": {"percent": 40}},
        {"tool": "biggest_folders", "args": {}},
        {"tool": "disk_health", "args": {}},
    ],
)
def test_m2_argument_types_and_defaults(llama, choice):
    answer(llama, json.dumps(choice))
    assert brain.decide("test") == choice


def test_search_text_containing_commands_stays_one_request(llama):
    query = "pause the music and set volume to 30"
    choice = {"tool": "web_search", "args": {"query": query}}
    answer(llama, json.dumps(choice))
    assert brain.decide_steps("Search for " + query) == [choice]
