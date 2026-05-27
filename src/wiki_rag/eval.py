"""Score wiki-rag against the golden set with Ragas."""

import wiki_rag._ragas_compat  # noqa: F401  must import before ragas

import asyncio
import json
from pathlib import Path
from typing import Any, cast

from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langfuse import get_client
from ragas import EvaluationDataset, evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import AnswerRelevancy, Faithfulness

from wiki_rag.config import settings
from wiki_rag.rag import _langfuse_handler, answer

GOLDEN_PATH = Path("eval/golden.jsonl")
RESULTS_PATH = Path("eval/results.json")


async def _answer_with_log(question: str) -> tuple[str, list[str], list[str]]:
    result = await answer(question)
    print(f"  answered: {question[:60]}")
    return result


async def _build_eval_dataset() -> EvaluationDataset:
    with GOLDEN_PATH.open() as f:
        golden = [json.loads(line) for line in f if line.strip()]

    # Fan out the RAG calls concurrently. The OpenAI client + Chroma + Redis all support
    # this; sequential awaits were costing roughly n x the per-question latency for no reason.
    results = await asyncio.gather(*(_answer_with_log(item["question"]) for item in golden))

    rows: list[dict[str, Any]] = [
        {
            "user_input": item["question"],
            "response": text,
            "retrieved_contexts": contexts,
            "reference": item["expected_answer"],
        }
        for item, (text, _sources, contexts) in zip(golden, results, strict=True)
    ]
    return EvaluationDataset.from_list(rows)


def main() -> None:
    # Prime the Langfuse singleton before evaluate() so traces from this run land in the UI.
    _ = _langfuse_handler()

    print(f"loading golden set from {GOLDEN_PATH}")
    dataset = asyncio.run(_build_eval_dataset())
    print(f"running ragas evaluation on {len(dataset)} questions")

    ragas_llm = LangchainLLMWrapper(
        ChatOpenAI(model="gpt-4o-mini", api_key=settings.openai_api_key)
    )
    ragas_embeddings = LangchainEmbeddingsWrapper(
        OpenAIEmbeddings(
            model="text-embedding-3-small",
            api_key=settings.openai_api_key,
        )
    )

    # ragas's evaluate() return type is statically wrong (it advertises Executor
    # but actually returns a Result with .to_pandas()). Casting to Any breaks the
    # type-unknown cascade through pandas.
    result = cast(Any, evaluate(
        dataset=dataset,
        metrics=[Faithfulness(), AnswerRelevancy()],
        llm=ragas_llm,
        embeddings=ragas_embeddings,
    ))

    print("\n=== Ragas scores ===")
    print(result)

    df = result.to_pandas()
    numeric_cols = [c for c in df.columns if df[c].dtype.kind in "fi"]
    summary: dict[str, Any] = {
        "n_questions": len(dataset),
        "metric_means": {c: float(df[c].mean()) for c in numeric_cols},
        "per_question": df.to_dict(orient="records"),
    }
    RESULTS_PATH.parent.mkdir(exist_ok=True)
    with RESULTS_PATH.open("w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(f"\nwrote {RESULTS_PATH}")

    get_client().flush()
    print("flushed langfuse")


if __name__ == "__main__":
    main()
