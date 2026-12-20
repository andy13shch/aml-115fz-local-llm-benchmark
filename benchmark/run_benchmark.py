"""
Скрипт бенчмарка локальных LLM на датасете комплаенса 115-ФЗ (90 кейсов).
Работает на стандартной библиотеке Python 3.10+ (без внешних зависимостей).

Поддерживает любой OpenAI-совместимый локальный сервер:
  - Ollama:     --base-url http://localhost:11434/v1 --model qwen2.5:14b-instruct-q4_K_M
  - LM Studio:  --base-url http://localhost:1234/v1  --model qwen2.5-14b-instruct
  - llama.cpp:  --base-url http://localhost:8080/v1  --model local-model

Примеры запуска:
  python benchmark/run_benchmark.py --validate-only
  python benchmark/run_benchmark.py --base-url http://localhost:11434/v1 --model qwen2.5:7b --limit 10
  python benchmark/run_benchmark.py --base-url http://localhost:11434/v1 --model qwen2.5:14b-instruct-q8_0 --structured
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schema" / "aml_115fz_schema.json"
DATASET_PATH = ROOT / "dataset" / "aml_115fz_benchmark.jsonl"
RESULTS_DIR = ROOT / "results"

SYSTEM_PROMPT = """Ты — старший аналитик финансового мониторинга российского банка (115-ФЗ, Положение ЦБ РФ № 375-П, 18-МР, 152-ФЗ).
Проанализируй входное досье клиента (профиль, операции, список приложенных документов, текст пояснения клиента) и верни СТРОГО валидный JSON без пояснений вне JSON и без markdown-разметки.

Обязательные поля JSON:
- client_inn: строка (10 или 12 цифр ИНН клиента)
- pii_categories_detected: массив из ["full_name", "passport_data", "phone_or_email", "bank_account_or_card", "inn_or_snils", "special_category_art10"]
- counterparties_inns: массив уникальных ИНН контрагентов (10 или 12 цифр)
- stated_purpose_category: одно из ["goods_supply", "construction_subcontract", "it_and_consulting", "logistics_transport", "loan_or_financial_aid", "salary_and_dividends", "other_or_unclear"]
- red_flags: массив из ["okved_mismatch", "transit_pattern", "cash_withdrawal_risk", "structuring_splitting", "shell_counterparty", "missing_primary_docs", "tax_burden_anomaly", "affiliation_risk", "date_or_amount_contradiction", "vague_economic_sense"]
- missing_documents: массив из ["contract", "upd_or_act", "transport_waybill", "tax_declaration", "staff_or_lease_proof", "source_of_funds_proof"]
- has_factual_contradiction: boolean (true, если есть прямое противоречие по датам, суммам, штату или фактам между карточкой/выпиской и текстом клиента)
- risk_level: одно из ["low", "medium", "high"]
- recommended_action: одно из ["approve", "request_more_docs", "escalate_to_officer", "block_and_report_rfm"]
- officer_summary_ru: строка 10–400 символов (краткое обоснование для офицера финмониторинга)

Дополнительные поля запрещены. Отвечай ТОЛЬКО JSON-объектом."""


def load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def load_dataset(limit: int | None = None) -> list[dict[str, Any]]:
    cases = []
    with DATASET_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases[:limit] if limit else cases


def validate_against_schema(obj: Any, schema: dict[str, Any]) -> list[str]:
    """Строгая валидация объекта против aml_115fz_schema.json без внешних пакетов."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["Root value is not a JSON object"]

    props = schema["properties"]
    required = set(schema.get("required", []))
    keys = set(obj.keys())

    missing = required - keys
    if missing:
        errors.append(f"Missing required keys: {sorted(missing)}")

    if schema.get("additionalProperties") is False:
        extra = keys - set(props.keys())
        if extra:
            errors.append(f"Unexpected extra keys: {sorted(extra)}")

    for k, spec in props.items():
        if k not in obj:
            continue
        val = obj[k]
        expected_type = spec["type"]

        if expected_type == "string":
            if not isinstance(val, str):
                errors.append(f"{k}: expected string, got {type(val).__name__}")
                continue
            if "enum" in spec and val not in spec["enum"]:
                errors.append(f"{k}: value '{val}' not in enum")
            if "pattern" in spec and not re.match(spec["pattern"], val):
                errors.append(f"{k}: value '{val}' failed pattern {spec['pattern']}")
            if "minLength" in spec and len(val) < spec["minLength"]:
                errors.append(f"{k}: length {len(val)} < minLength {spec['minLength']}")
            if "maxLength" in spec and len(val) > spec["maxLength"]:
                errors.append(f"{k}: length {len(val)} > maxLength {spec['maxLength']}")

        elif expected_type == "boolean":
            if not isinstance(val, bool):
                errors.append(f"{k}: expected boolean, got {type(val).__name__}")

        elif expected_type == "array":
            if not isinstance(val, list):
                errors.append(f"{k}: expected array, got {type(val).__name__}")
                continue
            if spec.get("uniqueItems") and len(val) != len(set(val)):
                errors.append(f"{k}: duplicate items found")
            item_spec = spec["items"]
            for i, item in enumerate(val):
                if not isinstance(item, str):
                    errors.append(f"{k}[{i}]: expected string")
                    continue
                if "enum" in item_spec and item not in item_spec["enum"]:
                    errors.append(f"{k}[{i}]: value '{item}' not in enum")
                if "pattern" in item_spec and not re.match(item_spec["pattern"], item):
                    errors.append(f"{k}[{i}]: value '{item}' failed pattern")

    return errors


def extract_json_object(raw_text: str) -> tuple[dict[str, Any] | None, str | None]:
    """Пытается распарсить JSON напрямую или извлечь из ```json ... ``` блока."""
    text = raw_text.strip()
    # Удаляем возможные <think>...</think> блоки у reasoning-моделей (DeepSeek-R1, QwQ, Qwen3)
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()

    try:
        parsed = json.loads(text)
        return (parsed, None) if isinstance(parsed, dict) else (None, "Parsed JSON is not an object")
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            return (parsed, None) if isinstance(parsed, dict) else (None, "Extracted JSON is not an object")
        except json.JSONDecodeError as e:
            return None, f"JSONDecodeError: {e}"
    return None, "No JSON object found in output"


def set_prf1(pred: set[str], gold: set[str]) -> tuple[float, float, float]:
    if not pred and not gold:
        return 1.0, 1.0, 1.0
    tp = len(pred & gold)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(gold) if gold else 0.0
    f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
    return p, r, f1


def call_local_llm(
    base_url: str,
    model: str,
    user_payload: str,
    schema: dict[str, Any],
    use_structured: bool,
    temperature: float,
    max_tokens: int,
    timeout: int,
) -> dict[str, Any]:
    """Вызов OpenAI-совместимого /chat/completions со стримингом для точного замера TTFT и tok/s."""
    url = base_url.rstrip("/") + "/chat/completions"
    body: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_payload},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if use_structured:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "aml_115fz_triage",
                "strict": True,
                "schema": schema,
            },
        }

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer local"},
        method="POST",
    )

    t_start = time.perf_counter()
    t_first_token: float | None = None
    chunks: list[str] = []
    usage: dict[str, Any] = {}
    token_chunks = 0

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line or not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if data_str == "[DONE]":
                break
            try:
                evt = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            if evt.get("usage"):
                usage = evt["usage"]
            choices = evt.get("choices") or []
            if choices:
                delta = choices[0].get("delta") or {}
                content = delta.get("content") or ""
                if content:
                    if t_first_token is None:
                        t_first_token = time.perf_counter()
                    chunks.append(content)
                    token_chunks += 1

    t_end = time.perf_counter()
    total_sec = t_end - t_start
    ttft_sec = (t_first_token - t_start) if t_first_token is not None else total_sec
    gen_sec = max(t_end - (t_first_token or t_start), 1e-6)

    completion_tokens = usage.get("completion_tokens") or token_chunks
    prompt_tokens = usage.get("prompt_tokens") or 0
    tps = completion_tokens / gen_sec if completion_tokens > 0 else 0.0

    return {
        "raw_text": "".join(chunks),
        "ttft_sec": round(ttft_sec, 4),
        "total_sec": round(total_sec, 4),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "tokens_per_sec": round(tps, 2),
    }


def evaluate_case(pred: dict[str, Any] | None, gold: dict[str, Any], schema_ok: bool) -> dict[str, Any]:
    if not pred:
        return {
            "json_valid": False,
            "schema_valid": False,
            "inn_exact": 0.0,
            "cp_f1": 0.0,
            "pii_f1": 0.0,
            "red_flags_f1": 0.0,
            "missing_docs_f1": 0.0,
            "purpose_exact": 0.0,
            "contradiction_exact": 0.0,
            "risk_exact": 0.0,
            "action_exact": 0.0,
        }

    _, _, cp_f1 = set_prf1(set(pred.get("counterparties_inns") or []), set(gold["counterparties_inns"]))
    _, _, pii_f1 = set_prf1(set(pred.get("pii_categories_detected") or []), set(gold["pii_categories_detected"]))
    _, _, rf_f1 = set_prf1(set(pred.get("red_flags") or []), set(gold["red_flags"]))
    _, _, md_f1 = set_prf1(set(pred.get("missing_documents") or []), set(gold["missing_documents"]))

    return {
        "json_valid": True,
        "schema_valid": schema_ok,
        "inn_exact": 1.0 if pred.get("client_inn") == gold["client_inn"] else 0.0,
        "cp_f1": round(cp_f1, 4),
        "pii_f1": round(pii_f1, 4),
        "red_flags_f1": round(rf_f1, 4),
        "missing_docs_f1": round(md_f1, 4),
        "purpose_exact": 1.0 if pred.get("stated_purpose_category") == gold["stated_purpose_category"] else 0.0,
        "contradiction_exact": 1.0 if pred.get("has_factual_contradiction") == gold["has_factual_contradiction"] else 0.0,
        "risk_exact": 1.0 if pred.get("risk_level") == gold["risk_level"] else 0.0,
        "action_exact": 1.0 if pred.get("recommended_action") == gold["recommended_action"] else 0.0,
    }


def validate_dataset_only(schema: dict[str, Any], cases: list[dict[str, Any]]) -> int:
    seen_ids: set[str] = set()
    err_count = 0
    for c in cases:
        cid = c.get("case_id", "<no-id>")
        if cid in seen_ids:
            print(f"[ERROR] Duplicate case_id: {cid}")
            err_count += 1
        seen_ids.add(cid)
        errs = validate_against_schema(c["ground_truth"], schema)
        if errs:
            print(f"[ERROR] {cid}: {errs}")
            err_count += 1
    if err_count == 0:
        print(f"[OK] All {len(cases)} cases passed strict JSON Schema validation.")
        return 0
    print(f"[FAIL] Found {err_count} invalid cases.")
    return 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark local LLMs on 115-FZ AML triage dataset.")
    parser.add_argument("--validate-only", action="store_true", help="Only validate dataset against JSON schema.")
    parser.add_argument("--base-url", default="http://localhost:11434/v1", help="OpenAI-compatible API base URL.")
    parser.add_argument("--model", default="", help="Model name as exposed by the local server.")
    parser.add_argument("--quant", default="unknown", help="Quantization label for summary table (e.g. Q4_K_M, Q8_0).")
    parser.add_argument("--limit", type=int, default=None, help="Run only first N cases (for quick smoke test).")
    parser.add_argument("--structured", action="store_true", help="Enable response_format json_schema.")
    parser.add_argument("--temperature", type=float, default=0.0, help="Sampling temperature (default 0.0).")
    parser.add_argument("--max-tokens", type=int, default=1024, help="Max output tokens.")
    parser.add_argument("--timeout", type=int, default=180, help="HTTP timeout per request in seconds.")
    args = parser.parse_args()

    schema = load_schema()
    cases = load_dataset(args.limit)

    if args.validate_only:
        sys.exit(validate_dataset_only(schema, cases))

    if not args.model:
        print("Error: --model is required when running benchmark.", file=sys.stderr)
        sys.exit(2)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_model = re.sub(r"[^a-zA-Z0-9_.-]+", "_", args.model)
    out_json = RESULTS_DIR / f"{safe_model}_{args.quant}_{ts}.json"
    summary_csv = RESULTS_DIR / "summary.csv"

    records: list[dict[str, Any]] = []
    print(f"Running benchmark: model={args.model} | quant={args.quant} | cases={len(cases)} | structured={args.structured}")

    for i, case in enumerate(cases, 1):
        cid = case["case_id"]
        user_payload = json.dumps(case["input"], ensure_ascii=False, indent=2)
        try:
            resp = call_local_llm(
                base_url=args.base_url,
                model=args.model,
                user_payload=user_payload,
                schema=schema,
                use_structured=args.structured,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
                timeout=args.timeout,
            )
            pred, parse_err = extract_json_object(resp["raw_text"])
            schema_errs = validate_against_schema(pred, schema) if pred else [parse_err or "Parse failed"]
            metrics = evaluate_case(pred, case["ground_truth"], schema_ok=(len(schema_errs) == 0))
            rec = {
                "case_id": cid,
                "gold_risk": case["ground_truth"]["risk_level"],
                "latency": {k: resp[k] for k in ("ttft_sec", "total_sec", "prompt_tokens", "completion_tokens", "tokens_per_sec")},
                "metrics": metrics,
                "schema_errors": schema_errs,
                "prediction": pred,
            }
        except (urllib.error.URLError, TimeoutError, Exception) as e:
            rec = {
                "case_id": cid,
                "gold_risk": case["ground_truth"]["risk_level"],
                "error": str(e),
                "latency": {"ttft_sec": 0.0, "total_sec": 0.0, "prompt_tokens": 0, "completion_tokens": 0, "tokens_per_sec": 0.0},
                "metrics": evaluate_case(None, case["ground_truth"], schema_ok=False),
                "schema_errors": [str(e)],
                "prediction": None,
            }
        records.append(rec)
        m = rec["metrics"]
        lat = rec["latency"]
        print(
            f"[{i:02d}/{len(cases)}] {cid} | schema={int(m['schema_valid'])} | risk={int(m['risk_exact'])} "
            f"| rf_F1={m['red_flags_f1']:.2f} | ttft={lat['ttft_sec']:.2f}s | {lat['tokens_per_sec']:.1f} tok/s"
        )

    def avg(field: str) -> float:
        return round(statistics.mean(r["metrics"][field] for r in records), 4)

    summary = {
        "timestamp": ts,
        "model": args.model,
        "quant": args.quant,
        "structured": args.structured,
        "num_cases": len(records),
        "json_valid_rate": avg("json_valid"),
        "schema_valid_rate": avg("schema_valid"),
        "inn_exact_rate": avg("inn_exact"),
        "counterparties_f1": avg("cp_f1"),
        "pii_f1": avg("pii_f1"),
        "red_flags_f1": avg("red_flags_f1"),
        "missing_docs_f1": avg("missing_docs_f1"),
        "purpose_exact_rate": avg("purpose_exact"),
        "contradiction_acc": avg("contradiction_exact"),
        "risk_level_acc": avg("risk_exact"),
        "action_acc": avg("action_exact"),
        "mean_ttft_sec": round(statistics.mean(r["latency"]["ttft_sec"] for r in records), 3),
        "mean_total_sec": round(statistics.mean(r["latency"]["total_sec"] for r in records), 3),
        "mean_tok_per_sec": round(statistics.mean(r["latency"]["tokens_per_sec"] for r in records), 2),
    }

    out_json.write_text(
        json.dumps({"summary": summary, "records": records}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    write_header = not summary_csv.exists()
    with summary_csv.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary.keys()))
        if write_header:
            writer.writeheader()
        writer.writerow(summary)

    print("\n=== SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Saved details -> {out_json}")
    print(f"Appended row  -> {summary_csv}")


if __name__ == "__main__":
    main()
