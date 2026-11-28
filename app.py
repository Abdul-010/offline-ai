import csv
import io
import json
from time import perf_counter

import requests
import streamlit as st

OLLAMA = "http://127.0.0.1:11434"

TESTS = [
    (
        "C++ output",
        'Give only the exact output: int x = 5; std::cout << x / 2 << " " << x % 2;',
        "2 1",
    ),
    (
        "Two Sum",
        "For [3, 3, 4] and target 6, return the two zero-based indices "
        "in ascending order as a JSON array only.",
        [0, 1],
    ),
    (
        "JSON extraction",
        'Return only a JSON object with keys "name" and "course". '
        "Asha studies C++.",
        {"name": "Asha", "course": "C++"},
    ),
]


def score(answer, expected):
    if isinstance(expected, str):
        return answer.strip() == expected
    try:
        return json.loads(answer) == expected
    except json.JSONDecodeError:
        return False


def stream_reply(model, messages, *, benchmark=False):
    options = {"num_ctx": 4096}
    if benchmark:
        options.update(temperature=0, num_predict=128)

    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "options": options,
    }
    if model.startswith("qwen3:"):
        payload["think"] = False

    with requests.post(
        f"{OLLAMA}/api/chat", json=payload, stream=True, timeout=(5, 120)
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines(chunk_size=1):
            if line:
                event = json.loads(line)
                if "error" in event:
                    raise RuntimeError(event["error"])
                yield event


def benchmark_prompt(model, prompt):
    start = perf_counter()
    first_text = None
    parts = []
    stats = None

    for event in stream_reply(
        model, [{"role": "user", "content": prompt}], benchmark=True
    ):
        content = event.get("message", {}).get("content", "")
        if content:
            if first_text is None:
                first_text = perf_counter() - start
            parts.append(content)
        if event.get("done"):
            stats = event

    elapsed = perf_counter() - start
    if stats is None:
        raise RuntimeError("Ollama ended the response before returning timing data.")

    duration_ns = stats.get("eval_duration", 0)
    return {
        "answer": "".join(parts),
        "first_text_s": round(first_text, 3) if first_text is not None else None,
        "total_s": round(elapsed, 3),
        "tokens_per_s": (
            round(stats.get("eval_count", 0) * 1e9 / duration_ns, 2)
            if duration_ns else None
        ),
    }


st.title("Offline AI Assistant")
try:
    response = requests.get(f"{OLLAMA}/api/tags", timeout=5)
    response.raise_for_status()
    models = [item["name"] for item in response.json()["models"]]
except requests.RequestException as error:
    st.error(f"Could not connect to Ollama. Open Ollama and reload. {error}")
    st.stop()

if not models:
    st.info("Download a local model with `ollama pull qwen3:4b`, then reload.")
    st.stop()

chat, benchmark = st.tabs(["Chat", "Benchmark"])

with chat:
    model = st.selectbox("Chat model", models)
    history = st.session_state.setdefault("chat_history", {}).setdefault(model, [])
    if st.button("Clear chat"):
        history.clear()

    for message in history:
        st.chat_message(message["role"]).markdown(message["content"])

    if prompt := st.chat_input("Ask your local model"):
        user_message = {"role": "user", "content": prompt}
        st.chat_message("user").markdown(prompt)

        def text_chunks():
            for event in stream_reply(model, [*history, user_message]):
                if content := event.get("message", {}).get("content"):
                    yield content

        with st.chat_message("assistant"):
            try:
                answer = st.write_stream(text_chunks())
            except (requests.RequestException, RuntimeError) as error:
                st.error(f"Chat failed. {error}")
            else:
                history.extend([user_message, {"role": "assistant", "content": answer}])

with benchmark:
    starters = [m for m in ("qwen2.5:3b", "qwen3:4b") if m in models]
    selected = st.multiselect("Models to compare", models, default=starters or models[:1])

    if st.button("Run benchmark", disabled=not selected):
        rows = []
        with st.spinner("Warming up and testing each model in order…"):
            for model in selected:
                try:
                    benchmark_prompt(model, "Reply with OK.")
                    for name, prompt, expected in TESTS:
                        result = benchmark_prompt(model, prompt)
                        rows.append({
                            "model": model,
                            "test": name,
                            "passed": score(result["answer"], expected),
                            **result,
                        })
                except (requests.RequestException, RuntimeError) as error:
                    st.error(f"{model} failed. {error}")
        st.session_state["benchmark_rows"] = rows

    if rows := st.session_state.get("benchmark_rows"):
        st.dataframe(rows, hide_index=True)
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        st.download_button("Download CSV", output.getvalue(), "benchmark.csv", "text/csv")