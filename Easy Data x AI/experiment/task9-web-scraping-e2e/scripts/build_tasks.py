#!/usr/bin/env python3
"""Generate pinned Harbor E2E tasks and PowerContext manifests for the Web scraping suite."""

from __future__ import annotations

import hashlib
import json
import stat
from pathlib import Path
from typing import Any

import yaml
from harbor.models.task.task import Task

SUITE_ROOT = Path(__file__).resolve().parents[1]
POWERCONTEXT_ROOT = SUITE_ROOT.parent / "powercontext"
SOURCE_PATH = SUITE_ROOT / "source" / "scraping-incidents.json"
HARBOR_TASKS_DIR = SUITE_ROOT / "harbor-tasks"
MANIFESTS_DIR = SUITE_ROOT / "tasks"

DOCKERFILE = """FROM python:3.12-slim-bookworm

ENV NO_PROXY="localhost,127.0.0.1,host-gateway,host.docker.internal" \\
    no_proxy="localhost,127.0.0.1,host-gateway,host.docker.internal"

RUN apt-get update -qq \\
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends curl ca-certificates \\
    && rm -rf /var/lib/apt/lists/* \\
    && python3 -m venv /opt/harbor-acp-venv \\
    && /opt/harbor-acp-venv/bin/pip install --no-cache-dir "agent-client-protocol==0.12.1" uv

WORKDIR /workspace
"""

TEST_SH = """#!/bin/sh
set -eu

if [ -e /logs/agent/powercontext-step-failed ]; then
    echo 0 > /logs/verifier/reward.txt
else
    echo 1 > /logs/verifier/reward.txt
fi
"""


def _write_executable(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _build_task_toml(case_id: str, step_names: list[str]) -> str:
    lines = [
        'version = "1.3"',
        'multi_step_reward_strategy = "final"',
        "",
        "[metadata]",
        'sample = "web-scraping"',
        "",
        "[agent]",
        "timeout_sec = 300.0",
        "",
        "[verifier]",
        "timeout_sec = 60.0",
        "",
        "[environment]",
        "build_timeout_sec = 300.0",
    ]
    for name in step_names:
        lines.extend(["", "[[steps]]", f'name = "{name}"'])
    return "\n".join(lines) + "\n"


def _escape_single_quotes(text: str) -> str:
    return text.replace("'", "\\'")


def _extra_probes(workload_id: str) -> list[dict[str, Any]]:
    if workload_id == "web-scrape-selector-handoff":
        return [
            {
                "id": "unrelated-checkout-abstention",
                "query": "What payment risk rule applies to checkout settlements?",
                "forbidden_context": ["div.sku-card-v2[data-sku-id]"],
            }
        ]
    if workload_id == "web-scrape-rate-limit-override":
        return [
            {
                "id": "unrelated-site-isolation",
                "query": "What proxy pool and selector apply to news-gamma articles?",
                "forbidden_context": ["residential-pool-hz"],
            }
        ]
    return []


def main() -> None:
    source_bytes = SOURCE_PATH.read_bytes()
    source_sha256 = hashlib.sha256(source_bytes).hexdigest()
    source_data = json.loads(source_bytes.decode("utf-8"))

    # Relative path from task9/powercontext (cwd when running powercontext-e2e)
    rel_source = "../web-scraping-e2e/source/scraping-incidents.json"
    rel_harbor_tasks = "../web-scraping-e2e/harbor-tasks"

    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)

    for case in source_data["cases"]:
        case_id: str = case["case_id"]
        workload_id: str = case["workload_id"]
        events: list[dict[str, Any]] = case["events"]
        query: str = case["query"]

        task_dir = HARBOR_TASKS_DIR / workload_id
        (task_dir / "environment").mkdir(parents=True, exist_ok=True)
        (task_dir / "environment" / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")
        _write_executable(task_dir / "tests" / "test.sh", TEST_SH)

        step_names: list[str] = []
        if len(events) == 1:
            step_names.append("capture")
            ev = events[0]
            instr = (
                f",powercontext.remember "
                f"text='{_escape_single_quotes(ev['content'])}' "
                f"kind='{case['scenario_type']}' "
                f"reason='Web scraping case {case_id} ({ev['speaker']} @ {ev['timestamp']})'\n"
            )
            step_dir = task_dir / "steps" / "capture"
            step_dir.mkdir(parents=True, exist_ok=True)
            (step_dir / "instruction.md").write_text(instr, encoding="utf-8")
        else:
            for idx, ev in enumerate(events, start=1):
                step_name = f"capture-{idx}"
                step_names.append(step_name)
                instr = (
                    f",powercontext.remember "
                    f"text='{_escape_single_quotes(ev['content'])}' "
                    f"kind='{case['scenario_type']}' "
                    f"reason='Web scraping case {case_id} event {ev['event_id']} ({ev['status']})'\n"
                )
                step_dir = task_dir / "steps" / step_name
                step_dir.mkdir(parents=True, exist_ok=True)
                (step_dir / "instruction.md").write_text(instr, encoding="utf-8")

        step_names.append("recall")
        recall_dir = task_dir / "steps" / "recall"
        recall_dir.mkdir(parents=True, exist_ok=True)
        (recall_dir / "instruction.md").write_text(
            f",powercontext.context query='{_escape_single_quotes(query)}'\n",
            encoding="utf-8",
        )

        (task_dir / "task.toml").write_text(_build_task_toml(case_id, step_names), encoding="utf-8")

        checksum = Task(task_dir).checksum

        primary_probe: dict[str, Any] = {
            "id": f"{workload_id}-primary",
            "query": query,
            "expected_context": case["expected_fragments"],
        }
        if case.get("forbidden_fragments"):
            primary_probe["forbidden_context"] = case["forbidden_fragments"]

        probes = [primary_probe, *_extra_probes(workload_id)]

        manifest: dict[str, Any] = {
            "schema": "powercontext.e2e-task/v1",
            "id": workload_id,
            "categories": [
                "acceptance",
                "web-scraping",
                "batch:web-scraping",
            ],
            "provenance": {
                "source": rel_source,
                "revision": source_sha256,
                "selection": f"web-scraping-v1/{case['scenario_type']}",
                "case_ids": [case_id, *[ev["event_id"] for ev in events]],
            },
            "dataset": {
                "path": rel_harbor_tasks,
                "task_id": workload_id,
                "checksum": checksum,
            },
            "execution": {
                "type": "bub",
                "model": False,
                "max_steps": 10,
                "max_tokens": 4096,
            },
            "evaluation": {
                "expected_memory": case["expected_fragments"],
                "probes": probes,
                "thresholds": {
                    "probe_coverage": 1,
                },
            },
        }

        manifest_path = MANIFESTS_DIR / f"{workload_id}.yaml"
        manifest_path.write_text(
            yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        print(f"Generated {workload_id}: checksum={checksum}")


if __name__ == "__main__":
    main()
