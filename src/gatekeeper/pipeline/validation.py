"""Accept a model completion only when it is one job-posting object.

Parsing stays strict JSON. When that fails, two syntactic recoveries run:
take the first object out of a fence or a preamble, and drop commas that
sit before ``}`` or ``]`` outside strings. A cut-off object stays invalid.
Closing a missing bracket would invent fields the model never wrote.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum

from pydantic import ValidationError

from gatekeeper.schemas.job_posting import JobPostingSchema

_FENCE = re.compile(r"^\s*```(?:json)?\s*(?P<body>.*?)\s*```\s*$", re.S | re.I)


class FailureKind(StrEnum):
    TRANSPORT = "transport_error"
    INVALID_JSON = "invalid_json"
    SCHEMA = "schema_violation"


@dataclass(frozen=True, slots=True)
class ValidationOutcome:
    """``detail`` lists error types and field paths only, never scraped text (CWE-532)."""

    document: JobPostingSchema | None
    failure: FailureKind | None
    detail: str

    @property
    def ok(self) -> bool:
        return self.document is not None


def strip_code_fences(raw: str) -> str:
    match = _FENCE.match(raw)
    return match.group("body") if match else raw.strip()


def _first_object(text: str) -> object:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        if start < 0:
            raise
        value, _end = json.JSONDecoder().raw_decode(text, start)
        return value


def _strip_trailing_commas(text: str) -> str:
    """Drop commas that sit before ``}`` or ``]`` outside of strings."""
    out: list[str] = []
    in_string = False
    escape = False
    index = 0
    while index < len(text):
        char = text[index]
        if in_string:
            out.append(char)
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == ",":
            look = index + 1
            while look < len(text) and text[look] in " \t\r\n":
                look += 1
            if look < len(text) and text[look] in "}]":
                index += 1
                continue
        out.append(char)
        index += 1
    return "".join(out)


def _json_value(text: str) -> object:
    """Parse strict JSON, then one wrapped object, then trailing commas.

    The comma pass runs only after both parses fail, and only when it
    actually changes the text. Truncation is not repaired.
    """
    stripped = strip_code_fences(text)
    try:
        return _first_object(stripped)
    except json.JSONDecodeError:
        repaired = _strip_trailing_commas(stripped)
        if repaired == stripped:
            raise
        return _first_object(repaired)


def validate_model_output(raw: str) -> ValidationOutcome:
    try:
        payload = _json_value(raw)
    except json.JSONDecodeError:
        return ValidationOutcome(None, FailureKind.INVALID_JSON, "JSONDecodeError")
    if not isinstance(payload, dict):
        return ValidationOutcome(None, FailureKind.SCHEMA, "top-level JSON is not an object")

    try:
        document = JobPostingSchema.model_validate(payload)
    except ValidationError as exc:
        fields = sorted(
            {".".join(str(part) for part in err["loc"]) or "<root>" for err in exc.errors()}
        )
        return ValidationOutcome(
            None, FailureKind.SCHEMA, f"schema_violation at {', '.join(fields)}"
        )

    return ValidationOutcome(document, None, "ok")
