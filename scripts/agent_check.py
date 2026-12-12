import json
from urllib.request import Request, urlopen
from uuid import uuid4


def main() -> None:
    session_id = str(uuid4())
    for message in (
        "Найди наушники до 4000 рублей",
        "А сколько их осталось в наличии?",
    ):
        payload = json.dumps({"session_id": session_id, "message": message}).encode("utf-8")
        request = Request(
            "http://127.0.0.1:8000/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=55) as response:
            print(json.load(response)["answer"])


if __name__ == "__main__":
    main()
