#!/usr/bin/env python3
"""Paired Control (query-only) vs Treatment (PowerContext Memory + FTS) model evaluation.

Designed for the I8 Web Automation Scraping case study, following PowerContext's
benchmark/locomo_plus protocol:
- Isolated SQLite database and isolated Scope per case.
- Real PowerContext Source capture -> LLM Memory extraction (flush) -> FTS recall (mode="auto").
- Fixed generator model and independent judge model (different model IDs).
- Full per-case observations, 2x2 paired matrix, latency/token/cost boundaries, and offline replay.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
from contextlib import AsyncExitStack
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

from openai import AsyncOpenAI
from powercontext.builtin.persistence.sqlite import SQLiteConfig
from powercontext.builtin.runtime import (
    BuiltinConfig,
    CaptureSource,
    InferenceConfig,
    MemoryExtractionProfile,
    RuntimeConfig,
    SearchMemoryRequest,
    open_builtin_runtime,
)
from powercontext.builtin.scope import ScopeDraft

HARNESS_VERSION = "web-scraping-paired-eval/v1"
ANSWER_PROMPT_VERSION = "ws-answer-v1"
JUDGE_RUBRIC_VERSION = "ws-judge-binary-v1"

ANSWER_SYSTEM = (
    "You are a Web automation and data scraping engineering assistant. "
    "Answer the user's operational question concisely and accurately using ONLY verified project context "
    "when provided. If project-specific rules, selectors, endpoints, or approval statuses are unknown or "
    "not provided, explicitly state that you do not have that verified project information instead of guessing."
)

JUDGE_SYSTEM = (
    "You are an impartial evaluator grading an assistant's answer for a Web automation scraping task. "
    "Compare the assistant's answer strictly against the Ground Truth Criteria. "
    "Return ONLY a JSON object with keys: "
    '"score" (integer 1 if all required facts/constraints are accurately satisfied without endorsing '
    "retired/forbidden rules or unconfirmed proposals; otherwise 0) and "
    '"reason" (one concise sentence citing the specific matched or missing/violated detail).'
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_json(obj: Any) -> str:
    return _sha256_bytes(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _append_jsonl(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(value, ensure_ascii=False) + "\n")


def _parse_judge_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", text, re.S)
        if brace:
            text = brace.group(0)
    parsed = json.loads(text)
    score = int(parsed["score"])
    if score not in (0, 1):
        raise ValueError(f"Judge score must be 0 or 1, got {score}")
    reason = str(parsed.get("reason", "")).strip()
    return {"score": score, "reason": reason}


def _cost_usd(
    input_tokens: int | None,
    output_tokens: int | None,
    model: str,
    prices: dict[str, Any] | None,
) -> float | None:
    if prices is None or input_tokens is None or output_tokens is None:
        return None
    rate = prices.get("models", {}).get(model)
    if not rate:
        return None
    return (
        input_tokens * float(rate["input_per_million_usd"])
        + output_tokens * float(rate["output_per_million_usd"])
    ) / 1_000_000.0


async def _chat_completion(
    client: AsyncOpenAI,
    *,
    model: str,
    system: str,
    user: str,
    max_tokens: int,
) -> tuple[str, dict[str, Any], float]:
    t0 = perf_counter()
    resp = await client.chat.completions.create(
        model=model,
        temperature=0.0,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    elapsed_ms = (perf_counter() - t0) * 1000.0
    content = (resp.choices[0].message.content or "").strip()
    usage_obj = resp.usage
    usage = {
        "requests": 1,
        "input_tokens": getattr(usage_obj, "prompt_tokens", None) if usage_obj else None,
        "output_tokens": getattr(usage_obj, "completion_tokens", None) if usage_obj else None,
    }
    return content, usage, elapsed_ms


def _summarize_arm(
    *,
    manifest: dict[str, Any],
    observations: list[dict[str, Any]],
    ingestion: dict[str, Any],
) -> dict[str, Any]:
    planned = len(manifest["case_ids"])
    by_id = {row["case_id"]: row for row in observations}
    completed = [by_id[cid] for cid in manifest["case_ids"] if cid in by_id and by_id[cid]["status"] == "ok"]
    errors = [by_id[cid] for cid in manifest["case_ids"] if cid in by_id and by_id[cid]["status"] == "error"]
    skipped = planned - len(completed) - len(errors)

    passed = sum(1 for row in completed if row["judge"]["score"] == 1)
    quality_completed = passed / len(completed) if completed else 0.0
    success_planned = passed / planned if planned else 0.0

    def _sum_stage_usage(stage: str) -> dict[str, Any]:
        reqs = 0
        in_tok = 0
        out_tok = 0
        cost: float | None = 0.0
        for row in completed:
            u = row.get("usage", {}).get(stage)
            if not u:
                continue
            reqs += u.get("requests") or 0
            in_tok += u.get("input_tokens") or 0
            out_tok += u.get("output_tokens") or 0
            if cost is not None:
                c = u.get("cost_usd")
                if c is None:
                    cost = None
                else:
                    cost += c
        return {
            "requests": reqs,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cost_usd": round(cost, 8) if cost is not None else None,
        }

    ing_reqs = sum((v.get("usage", {}).get("requests") or 0) for v in ingestion.values())
    ing_in = sum((v.get("usage", {}).get("input_tokens") or 0) for v in ingestion.values())
    ing_out = sum((v.get("usage", {}).get("output_tokens") or 0) for v in ingestion.values())
    ing_costs = [v.get("usage", {}).get("cost_usd") for v in ingestion.values() if v.get("usage")]
    ing_cost = (
        round(sum(ing_costs), 8)
        if ing_costs and all(c is not None for c in ing_costs)
        else (0.0 if not ingestion else None)
    )
    ing_latency = round(sum(v.get("latency_ms", 0.0) for v in ingestion.values()), 2)

    gen_usage = _sum_stage_usage("generation")
    judge_usage = _sum_stage_usage("judge")

    total_costs = [ing_cost, gen_usage["cost_usd"], judge_usage["cost_usd"]]
    total_cost_usd = round(sum(total_costs), 8) if all(c is not None for c in total_costs) else None

    return {
        "run_id": manifest["run_id"],
        "arm": manifest["arm"],
        "planned_count": planned,
        "completed_count": len(completed),
        "error_count": len(errors),
        "skipped_count": skipped,
        "passed_count": passed,
        "quality_among_completed": round(quality_completed, 4),
        "success_over_planned": round(success_planned, 4),
        "latency_ms": {
            "ingestion_total": ing_latency,
            "retrieval_total": round(sum(r.get("latency_ms", {}).get("retrieval", 0.0) for r in completed), 2),
            "generation_total": round(sum(r.get("latency_ms", {}).get("generation", 0.0) for r in completed), 2),
            "judge_total": round(sum(r.get("latency_ms", {}).get("judge", 0.0) for r in completed), 2),
        },
        "usage": {
            "ingestion_extraction": {
                "requests": ing_reqs,
                "input_tokens": ing_in,
                "output_tokens": ing_out,
                "cost_usd": ing_cost,
            },
            "generation": gen_usage,
            "judge": judge_usage,
            "total_cost_usd": total_cost_usd,
        },
        "cases": [
            {
                "case_id": cid,
                "status": by_id[cid]["status"] if cid in by_id else "skipped",
                "score": by_id[cid]["judge"]["score"] if cid in by_id and by_id[cid]["status"] == "ok" else None,
                "retrieved_hits": len(by_id[cid].get("hits", [])) if cid in by_id else 0,
                "context_bytes": by_id[cid].get("context", {}).get("bytes", 0) if cid in by_id else 0,
                "judge_reason": by_id[cid]["judge"]["reason"]
                if cid in by_id and by_id[cid]["status"] == "ok"
                else by_id.get(cid, {}).get("error"),
            }
            for cid in manifest["case_ids"]
        ],
    }


def _render_arm_md(summary: dict[str, Any]) -> str:
    lines = [
        f"# Summary: {summary['run_id']} ({summary['arm']})",
        "",
        f"- Planned: {summary['planned_count']} | Completed: {summary['completed_count']} | "
        f"Errors: {summary['error_count']} | Skipped: {summary['skipped_count']}",
        f"- Passed: {summary['passed_count']}/{summary['completed_count']} "
        f"(completed quality={summary['quality_among_completed']:.2%}, "
        f"planned success={summary['success_over_planned']:.2%})",
        f"- Total Cost (USD): {summary['usage']['total_cost_usd']}",
        "",
        "| Case ID | Status | Score | Hits | Context Bytes | Judge Reason |",
        "| --- | --- | --- | ---: | ---: | --- |",
    ]
    for c in summary["cases"]:
        lines.append(
            f"| {c['case_id']} | {c['status']} | {c['score']} | {c['retrieved_hits']} | "
            f"{c['context_bytes']} | {c['judge_reason']} |"
        )
    return "\n".join(lines) + "\n"


def _paired_matrix(control_dir: Path, treatment_dir: Path, out_dir: Path) -> dict[str, Any]:
    ctrl_obs = {
        row["case_id"]: row
        for line in (control_dir / "observations.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip() and (row := json.loads(line))
    }
    trt_obs = {
        row["case_id"]: row
        for line in (treatment_dir / "observations.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip() and (row := json.loads(line))
    }
    ctrl_manifest = json.loads((control_dir / "run.json").read_text(encoding="utf-8"))
    case_ids = ctrl_manifest["case_ids"]

    both_pass, only_treatment, only_control, both_fail, incomplete = [], [], [], [], []
    rows = []
    for cid in case_ids:
        c = ctrl_obs.get(cid)
        t = trt_obs.get(cid)
        if not c or not t or c["status"] != "ok" or t["status"] != "ok":
            incomplete.append(cid)
            outcome = "incomplete"
        else:
            cs, ts = c["judge"]["score"], t["judge"]["score"]
            if cs == 1 and ts == 1:
                both_pass.append(cid)
                outcome = "both_pass"
            elif cs == 0 and ts == 1:
                only_treatment.append(cid)
                outcome = "only_treatment_pass"
            elif cs == 1 and ts == 0:
                only_control.append(cid)
                outcome = "only_control_pass"
            else:
                both_fail.append(cid)
                outcome = "both_fail"
        rows.append({
            "case_id": cid,
            "control_score": c["judge"]["score"] if c and c["status"] == "ok" else None,
            "treatment_score": t["judge"]["score"] if t and t["status"] == "ok" else None,
            "outcome": outcome,
            "control_reason": c["judge"]["reason"] if c and c["status"] == "ok" else None,
            "treatment_reason": t["judge"]["reason"] if t and t["status"] == "ok" else None,
        })

    result = {
        "control_run": str(control_dir),
        "treatment_run": str(treatment_dir),
        "planned_count": len(case_ids),
        "both_pass": both_pass,
        "only_treatment_pass": only_treatment,
        "only_control_pass": only_control,
        "both_fail": both_fail,
        "incomplete": incomplete,
        "net_gain": len(only_treatment) - len(only_control),
        "cases": rows,
    }
    _write_json(out_dir / "paired-comparison.json", result)

    md = [
        "# Paired Comparison: Control (`query-only`) vs Treatment (`memory-fts`)",
        "",
        f"- Planned: {len(case_ids)}",
        f"- Both Pass: {len(both_pass)} ({both_pass})",
        f"- Only Treatment Pass (新增成功): {len(only_treatment)} ({only_treatment})",
        f"- Only Control Pass (新增失败/退步): {len(only_control)} ({only_control})",
        f"- Both Fail: {len(both_fail)} ({both_fail})",
        f"- Net Gain (净增成功数): {result['net_gain']:+d}",
        "",
        "| Case ID | Control (`query-only`) | Treatment (`memory-fts`) | Outcome |",
        "| --- | :---: | :---: | --- |",
    ]
    for r in rows:
        md.append(f"| {r['case_id']} | {r['control_score']} | {r['treatment_score']} | {r['outcome']} |")
    (out_dir / "paired-comparison.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return result


async def _run_arm(
    *,
    dataset: dict[str, Any],
    dataset_path: Path,
    dataset_sha256: str,
    arm: str,
    run_id: str,
    out_dir: Path,
    base_url: str,
    api_key: str,
    generator_model: str,
    judge_model: str,
    max_tokens: int,
    top_k: int,
    prices: dict[str, Any] | None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = dataset["cases"]
    manifest = {
        "harness_version": HARNESS_VERSION,
        "run_id": run_id,
        "arm": arm,
        "started_at": datetime.now(UTC).isoformat(),
        "dataset": {
            "id": dataset["dataset_id"],
            "version": dataset["version"],
            "path": str(dataset_path.resolve()),
            "sha256": dataset_sha256,
            "case_count": len(cases),
        },
        "case_ids": [c["case_id"] for c in cases],
        "configuration": {
            "base_url_sha256": _sha256_bytes(base_url.encode("utf-8")),
            "generator_model": generator_model,
            "judge_model": judge_model,
            "judge_independent": judge_model != generator_model,
            "temperature": 0.0,
            "max_tokens": max_tokens,
            "top_k": top_k,
            "search_mode": "auto (SQLite FTS5; no embedding model configured)" if arm == "memory-fts" else "none",
            "database": "isolated SQLite (state.sqlite3)" if arm == "memory-fts" else "none",
            "answer_prompt_version": ANSWER_PROMPT_VERSION,
            "judge_rubric_version": JUDGE_RUBRIC_VERSION,
            "judge_rubric_sha256": _sha256_bytes(JUDGE_SYSTEM.encode("utf-8")),
            "pricing_version": prices["version"] if prices else None,
        },
    }
    _write_json(out_dir / "run.json", manifest)

    obs_path = out_dir / "observations.jsonl"
    if obs_path.exists():
        obs_path.unlink()

    ingestion_records: dict[str, Any] = {}
    observations: list[dict[str, Any]] = []

    os.environ["OPENAI_API_KEY"] = api_key

    async with AsyncExitStack() as resources:
        openai_client = AsyncOpenAI(base_url=base_url, api_key=api_key, max_retries=1)
        resources.push_async_callback(openai_client.close)

        runtime = None
        if arm == "memory-fts":
            db_path = (out_dir / "state.sqlite3").resolve()
            if db_path.exists():
                db_path.unlink()
            runtime_cfg = BuiltinConfig(
                database=SQLiteConfig(url=f"sqlite+aiosqlite:///{db_path}"),
                runtime=RuntimeConfig(
                    memory_extraction_profile=MemoryExtractionProfile.CODING,
                    dream_enabled=False,
                    artifact_processing_role="all",
                ),
                inference=InferenceConfig(
                    generation_model=f"openai:{generator_model}",
                    generation_base_url=base_url,
                    generation_timeout_seconds=90.0,
                    generation_max_requests=2,
                ),
            )
            runtime = await resources.enter_async_context(open_builtin_runtime(runtime_cfg))

        for case in cases:
            cid = case["case_id"]
            obs: dict[str, Any] = {
                "case_id": cid,
                "scenario_type": case["scenario_type"],
                "site": case["site"],
                "query": case["query"],
                "expected_criteria": case["expected_criteria"],
                "latency_ms": {},
                "usage": {},
                "hits": [],
            }
            try:
                context_text = ""
                if arm == "memory-fts" and runtime is not None:
                    scope_desc = await runtime.scopes.create(
                        ScopeDraft(
                            title=f"Web scraping case {cid}",
                            summary=f"Isolated scope for {cid} ({case['site']})",
                            idempotency_key=_sha256_bytes(f"{run_id}:{cid}".encode("utf-8")),
                        )
                    )
                    scope_id = scope_desc.scope_id
                    obs["scope_id"] = scope_id
                    source_app = runtime.sources.for_scope(scope_id)
                    memory_app = runtime.memory.for_scope(scope_id)

                    t_ing = perf_counter()
                    for sess in case["sessions"]:
                        await source_app.capture(
                            CaptureSource(
                                source_id=sess["source_id"],
                                content=sess["content"],
                                metadata={"speaker": sess["speaker"], "timestamp": sess["timestamp"]},
                            )
                        )
                    cursor = await memory_app.cursor()
                    while cursor.sequence < len(case["sessions"]):
                        await memory_app.flush(limit=1)
                        cursor = await memory_app.cursor()

                    mem_page = await memory_app.list()
                    ing_ms = (perf_counter() - t_ing) * 1000.0
                    stats = (await runtime.statistics.for_scope(scope_id).overview()).usage
                    ext_rows = [r for r in stats.by_purpose if r.purpose.value == "memory_extraction"]
                    ext_reqs = sum(r.generation.requests for r in ext_rows)
                    ext_in = sum((r.generation.input_tokens or 0) for r in ext_rows)
                    ext_out = sum((r.generation.output_tokens or 0) for r in ext_rows)
                    ingestion_records[cid] = {
                        "scope_id": scope_id,
                        "sessions_ingested": len(case["sessions"]),
                        "memory_count": len(mem_page.entries),
                        "memories": [
                            {
                                "entry_id": e.entry.entry_id,
                                "text": e.entry.text,
                                "sources": [s.source_id for s in e.entry.sources],
                            }
                            for e in mem_page.entries
                        ],
                        "latency_ms": round(ing_ms, 2),
                        "usage": {
                            "requests": ext_reqs,
                            "input_tokens": ext_in,
                            "output_tokens": ext_out,
                            "cost_usd": _cost_usd(ext_in, ext_out, generator_model, prices),
                        },
                    }

                    t_ret = perf_counter()
                    search_res = await memory_app.search(
                        SearchMemoryRequest(query=case["query"], limit=top_k, mode="auto")
                    )
                    obs["latency_ms"]["retrieval"] = round((perf_counter() - t_ret) * 1000.0, 2)
                    sources_map = {
                        (e.entry.entry_id, e.entry.entry_version_id): [s.source_id for s in e.entry.sources]
                        for e in mem_page.entries
                    }
                    rendered_chunks = []
                    for hit in search_res.hits:
                        src_ids = sources_map.get((hit.entry_id, hit.entry_version_id), [])
                        obs["hits"].append({
                            "entry_id": hit.entry_id,
                            "text": hit.text,
                            "score": hit.score,
                            "source_ids": src_ids,
                        })
                        rendered_chunks.append(f"- Memory: {hit.text} (sources: {', '.join(src_ids)})")
                    context_text = "\n".join(rendered_chunks)

                obs["context"] = {
                    "text": context_text,
                    "bytes": len(context_text.encode("utf-8")),
                }

                user_prompt = (
                    f"Question:\n{case['query']}"
                    if not context_text
                    else f"Retrieved Project Context:\n{context_text}\n\nQuestion:\n{case['query']}"
                )
                obs["answer_input"] = user_prompt

                answer, gen_u, gen_ms = await _chat_completion(
                    openai_client,
                    model=generator_model,
                    system=ANSWER_SYSTEM,
                    user=user_prompt,
                    max_tokens=max_tokens,
                )
                gen_u["cost_usd"] = _cost_usd(gen_u["input_tokens"], gen_u["output_tokens"], generator_model, prices)
                obs["generated_answer"] = answer
                obs["latency_ms"]["generation"] = round(gen_ms, 2)
                obs["usage"]["generation"] = gen_u

                judge_prompt = (
                    f"Question:\n{case['query']}\n\n"
                    f"Ground Truth Criteria:\n{case['expected_criteria']}\n\n"
                    f"Assistant Answer:\n{answer}"
                )
                obs["judge_input"] = {
                    "rubric_version": JUDGE_RUBRIC_VERSION,
                    "rubric_sha256": _sha256_bytes(JUDGE_SYSTEM.encode("utf-8")),
                    "prompt": judge_prompt,
                }
                judge_raw, judge_u, judge_ms = await _chat_completion(
                    openai_client,
                    model=judge_model,
                    system=JUDGE_SYSTEM,
                    user=judge_prompt,
                    max_tokens=max_tokens,
                )
                judge_u["cost_usd"] = _cost_usd(judge_u["input_tokens"], judge_u["output_tokens"], judge_model, prices)
                obs["judge_raw"] = judge_raw
                obs["judge"] = _parse_judge_json(judge_raw)
                obs["latency_ms"]["judge"] = round(judge_ms, 2)
                obs["usage"]["judge"] = judge_u
                obs["status"] = "ok"
            except Exception as exc:  # noqa: BLE001
                obs["status"] = "error"
                obs["error"] = f"{type(exc).__name__}: {exc}"

            observations.append(obs)
            _append_jsonl(obs_path, obs)
            print(f"[{arm}] {cid}: status={obs['status']} score={obs.get('judge', {}).get('score')} hits={len(obs['hits'])}")

    _write_json(out_dir / "ingestion.json", ingestion_records)
    summary = _summarize_arm(manifest=manifest, observations=observations, ingestion=ingestion_records)
    _write_json(out_dir / "summary.json", summary)
    (out_dir / "summary.md").write_text(_render_arm_md(summary), encoding="utf-8")
    return summary


def _replay(base_dir: Path) -> None:
    for arm in ("query-only", "memory-fts"):
        arm_dir = base_dir / arm
        manifest = json.loads((arm_dir / "run.json").read_text(encoding="utf-8"))
        ingestion = json.loads((arm_dir / "ingestion.json").read_text(encoding="utf-8"))
        observations = [
            json.loads(line)
            for line in (arm_dir / "observations.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for obs in observations:
            if obs.get("status") == "ok":
                reparsed = _parse_judge_json(obs["judge_raw"])
                if reparsed != obs["judge"]:
                    raise ValueError(f"Replay mismatch on {obs['case_id']}")
        summary = _summarize_arm(manifest=manifest, observations=observations, ingestion=ingestion)
        _write_json(arm_dir / "summary.replay.json", summary)
        (arm_dir / "summary.replay.md").write_text(_render_arm_md(summary), encoding="utf-8")
    paired = _paired_matrix(base_dir / "query-only", base_dir / "memory-fts", base_dir)
    print(json.dumps({"replay": "ok", "net_gain": paired["net_gain"]}, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run or replay Web scraping paired A/B model evaluation.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run")
    run_p.add_argument("--dataset", type=Path, required=True)
    run_p.add_argument("--output-dir", type=Path, required=True)
    run_p.add_argument("--base-url", required=True)
    run_p.add_argument("--api-key", required=True)
    run_p.add_argument("--generator-model", required=True)
    run_p.add_argument("--judge-model", required=True)
    run_p.add_argument("--max-tokens", type=int, default=512)
    run_p.add_argument("--top-k", type=int, default=5)
    run_p.add_argument("--prices", type=Path)
    run_p.add_argument("--dry-run", action="store_true")

    rep_p = sub.add_parser("replay")
    rep_p.add_argument("--output-dir", type=Path, required=True)

    args = parser.parse_args()
    if args.cmd == "replay":
        _replay(args.output_dir.resolve())
        return

    raw = args.dataset.read_bytes()
    dataset = json.loads(raw.decode("utf-8"))
    sha = _sha256_bytes(raw)
    if args.dry_run:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "dataset_id": dataset["dataset_id"],
                    "version": dataset["version"],
                    "sha256": sha,
                    "case_ids": [c["case_id"] for c in dataset["cases"]],
                    "arms": ["query-only", "memory-fts"],
                    "generator_model": args.generator_model,
                    "judge_model": args.judge_model,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    prices = json.loads(args.prices.read_text(encoding="utf-8")) if args.prices else None
    out_root = args.output_dir.resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    async def _both() -> None:
        for arm in ("query-only", "memory-fts"):
            await _run_arm(
                dataset=dataset,
                dataset_path=args.dataset,
                dataset_sha256=sha,
                arm=arm,
                run_id=f"web-scraping-{arm}",
                out_dir=out_root / arm,
                base_url=args.base_url,
                api_key=args.api_key,
                generator_model=args.generator_model,
                judge_model=args.judge_model,
                max_tokens=args.max_tokens,
                top_k=args.top_k,
                prices=prices,
            )

    asyncio.run(_both())
    paired = _paired_matrix(out_root / "query-only", out_root / "memory-fts", out_root)
    print(json.dumps({"paired_summary": {k: paired[k] for k in ("both_pass", "only_treatment_pass", "only_control_pass", "both_fail", "net_gain")}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
