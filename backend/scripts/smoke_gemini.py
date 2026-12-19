"""Manual check that your Gemini key works and structured output comes back valid.

Run from the backend/ folder:  python -m scripts.smoke_gemini
"""

from pydantic import BaseModel, ConfigDict

from app.services.gemini import GeminiError, generate_structured


class Person(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    skills: list[str]


def main() -> None:
    try:
        person = generate_structured(
            "Extract the person: Ada Lovelace writes programs in Python and Rust.",
            Person,
            system_instruction="Extract only facts that are stated in the text.",
        )
    except GeminiError as exc:
        print(f"FAILED ({exc.status_code}): {exc}")
        raise SystemExit(1) from exc
    print("OK:", person.model_dump())


if __name__ == "__main__":
    main()