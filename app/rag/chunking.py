import tiktoken

encoding = tiktoken.get_encoding("cl100k_base")


def split_text(
    text: str,
    chunk_size: int = 300,
    overlap: int = 50,
) -> list[str]:

    if chunk_size <= 0 or not 0 <= overlap < chunk_size:
        raise ValueError("Invalid chunk size or overlap")

    if not text.strip():
        return []

    tokens = encoding.encode_ordinary(text)
    chunks = []

    token_bytes = [
        encoding.decode_single_token_bytes(token)
        for token in tokens
    ]

    def is_boundary(index: int) -> bool:
        if index == len(tokens):
            return True

        return (token_bytes[index][0] & 0xC0) != 0x80

    start = 0

    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))

        while end > start and not is_boundary(end):
            end -= 1

        if end == start:
            raise ValueError("Chunk size is too small")

        chunk = encoding.decode(
            tokens[start:end],
            errors="strict",
        )

        chunks.append(chunk)

        if end == len(tokens):
            break

        start = max(start + 1, end - overlap)

        while not is_boundary(start):
            start += 1

    return chunks