def precision_at_k(
    retrieved: list[str],
    expected: list[str],
    k: int,
) -> float:
    if k <= 0:
        raise ValueError("k must be positive")

    retrieved_at_k = set(retrieved[:k])
    relevant = set(expected)

    intersection = retrieved_at_k & relevant

    return len(intersection) / k


def recall_at_k(
    retrieved: list[str],
    expected: list[str],
    k: int,
) -> float:
    if k <= 0:
        raise ValueError("k must be positive")

    retrieved_at_k = set(retrieved[:k])
    relevant = set(expected)

    intersection = retrieved_at_k & relevant

    return len(intersection) / len(relevant) if relevant else 0.0


def reciprocal_rank(
    retrieved: list[str],
    expected: list[str],
) -> float:
    for i in range(len(retrieved)):
        if retrieved[i] in expected:
            return 1 / (i + 1)
    return 0.0