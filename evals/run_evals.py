import asyncio
import json
from pathlib import Path
from time import perf_counter

from openai import AsyncOpenAI

from app.extraction import extract_attributes
from app.prompts import ZERO_SHOT_PROMPT, FEW_SHOT_PROMPT

DATASET_PATH = Path(__file__).parent / "dataset.json"
RESULTS_PATH = Path(__file__).parent / "results.json"


def load_dataset(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def ratio(correct, total):
    return round(correct / total, 4) if total else None


async def evaluate(prompt_name, prompt, dataset, client: AsyncOpenAI):
    total = len(dataset)

    category_correct = 0
    fields_correct = 0
    fields_total = 0

    exact_matches = 0
    successful = 0

    unknown_correct = 0
    unknown_total = 0

    known_correct = 0
    known_total = 0

    latencies = []
    errors = []

    for index, item in enumerate(dataset, start=1):
        description = item["description"]
        expected = item["expected"]

        fields_total += len(expected)
        unknown_total += sum(
            value is None for value in expected.values()
        )
        known_total += sum(
            value is not None for value in expected.values()
        )

        start = perf_counter()

        try:
            result = await extract_attributes(
                client=client,
                description=description,
                prompt=prompt,
            )

            actual = result.model_dump()
            successful += 1

        except Exception as exc:
            errors.append({
                "index": index,
                "description": description,
                "error": str(exc),
            })
            print(f"{prompt_name}: {index}/{total} ERROR")
            continue

        finally:
            latencies.append(perf_counter() - start)

        if actual["category"] == expected["category"]:
            category_correct += 1

        if actual == expected:
            exact_matches += 1

        mismatches = {}

        for field, expected_value in expected.items():
            actual_value = actual.get(field)

            is_correct = (
                    field in actual
                    and actual_value == expected_value
            )

            if is_correct:
                fields_correct += 1

                if expected_value is None:
                    unknown_correct += 1
                else:
                    known_correct += 1

            else:
                mismatches[field] = {
                    "expected": expected_value,
                    "actual": actual_value,
                }

        if mismatches:
            errors.append({
                "index": index,
                "description": description,
                "mismatches": mismatches,
            })

        status = "FAIL" if mismatches else "OK"
        print(f"{prompt_name}: {index}/{total} {status}")

    return {
        "prompt": prompt_name,
        "total_samples": total,
        "category_accuracy": ratio(category_correct, total),
        "field_accuracy": ratio(fields_correct, fields_total),
        "exact_match": ratio(exact_matches, total),
        "unknown_field_accuracy": ratio(
            unknown_correct, unknown_total
        ),
        "known_field_accuracy": ratio(
            known_correct, known_total
        ),
        "success_rate": ratio(successful, total),
        "average_latency": round(
            sum(latencies) / total, 3
        ) if total else None,
        "errors": errors,
    }



async def main():
    dataset = load_dataset(path=DATASET_PATH)

    if not dataset:
        raise ValueError("Dataset is empty")

    results = []

    async with AsyncOpenAI(
        timeout=30.0,
        max_retries=2,
    ) as client:
        for name, prompt in [
            ("zero_shot", ZERO_SHOT_PROMPT),
            ("few_shot", FEW_SHOT_PROMPT),
        ]:
            metrics = await evaluate(
                prompt_name=name,
                prompt=prompt,
                dataset=dataset,
                client=client,
            )
            results.append(metrics)

    RESULTS_PATH.write_text(
        json.dumps(
            results,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    for result in results:
        print(f"\nPrompt: {result['prompt']}")

        for key, value in result.items():
            if key not in ("prompt", "errors"):
                print(f"{key}: {value}")


asyncio.run(main())