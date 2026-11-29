"""Row models for every ingestible kind. Unknown extra fields are ignored, never stored."""
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

QUERY_ID = r'^[A-Za-z0-9_.:-]{1,64}$'


class Row(BaseModel):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)


def rubric_texts(value: Any) -> tuple[str, str, str]:
    """A rubric is an object with exactly the keys "0", "1" and "2", each a non-empty text."""
    if not isinstance(value, dict) or set(map(str, value)) != {'0', '1', '2'}:
        raise ValueError('rubric must have exactly the keys "0", "1" and "2"')
    texts = {str(k): v for k, v in value.items()}
    if not all(isinstance(texts[g], str) and texts[g].strip() for g in '012'):
        raise ValueError('rubric criteria must be non-empty strings')
    return texts['0'].strip(), texts['1'].strip(), texts['2'].strip()


class QueryRow(Row):
    query_id: str = Field(pattern=QUERY_ID)
    text_ar: str | None = Field(None, min_length=1, max_length=2000)
    text_en: str | None = Field(None, max_length=2000)
    split: str | None = Field(None, pattern=r'^(test|dev|train)$')
    status: str | None = Field(None, pattern=r'^(active|held_out|retired)$')
    tags: dict[str, list[str]] | None = None
    rubric: tuple[str, str, str] | None = None

    @model_validator(mode='before')
    @classmethod
    def aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            data = dict(data)
            for alias in ('query', 'text', 'query_ar'):
                if alias in data and 'text_ar' not in data:
                    data['text_ar'] = data.pop(alias)
            if 'query_en' in data and 'text_en' not in data:
                data['text_en'] = data.pop('query_en')
        return data

    @field_validator('tags', mode='before')
    @classmethod
    def normalise_tags(cls, value: Any) -> Any:
        # Accept {"retrieval": "dense"}, {"retrieval": ["dense"]} or ["retrieval:dense", "topic:prayer"].
        if value is None:
            return None
        if isinstance(value, list):
            tags: dict[str, list[str]] = {}
            for item in value:
                if not isinstance(item, str) or ':' not in item:
                    raise ValueError('list tags must look like "facet:value"')
                facet, tag = item.split(':', 1)
                tags.setdefault(facet.strip(), []).append(tag.strip())
            return tags
        if isinstance(value, dict):
            return {str(k): ([v] if isinstance(v, str) else v) for k, v in value.items()}
        raise ValueError('tags must be an object or a list of "facet:value" strings')

    @field_validator('rubric', mode='before')
    @classmethod
    def check_rubric(cls, value: Any) -> Any:
        return None if value is None else rubric_texts(value)


class RubricRow(Row):
    query_id: str = Field(pattern=QUERY_ID)
    rubric: tuple[str, str, str]

    @field_validator('rubric', mode='before')
    @classmethod
    def check_rubric(cls, value: Any) -> Any:
        return rubric_texts(value)


class PoolRow(Row):
    query_id: str = Field(pattern=QUERY_ID)
    hadith_id: int = Field(ge=1)
    text: str | None = None
    query: str | None = None
    rubric: tuple[str, str, str] | None = None
    sources: list[str] | None = None

    @model_validator(mode='before')
    @classmethod
    def aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            data = dict(data)
            for alias in ('arabic_text', 'text_snapshot'):
                if alias in data and 'text' not in data:
                    data['text'] = data.pop(alias)
            if 'systems' in data and 'sources' not in data:
                data['sources'] = data.pop('systems')
        return data

    @field_validator('rubric', mode='before')
    @classmethod
    def check_rubric(cls, value: Any) -> Any:
        return None if value is None else rubric_texts(value)


class JudgmentRow(Row):
    query_id: str = Field(pattern=QUERY_ID)
    hadith_id: int = Field(ge=1)
    grade: StrictInt
    justification: str | None = None
    needs_second_opinion: bool = False
    model: str | None = None

    @field_validator('grade')
    @classmethod
    def check_grade(cls, value: int) -> int:
        if value not in (0, 1, 2):
            raise ValueError('grade must be 0, 1 or 2')
        return value


class RunRow(Row):
    system: str = Field(min_length=1, max_length=64, pattern=r'^[A-Za-z0-9_.+-]+$')
    query_id: str = Field(pattern=QUERY_ID)
    hadith_id: int = Field(ge=1)
    rank: int = Field(ge=1)
    score: float | None = None

    @model_validator(mode='before')
    @classmethod
    def aliases(cls, data: Any) -> Any:
        if isinstance(data, dict) and 'run' in data and 'system' not in data:
            data = {**data, 'system': data['run']}
        return data


class SampleTask(Row):
    query: str | None = None
    rubric: tuple[str, str, str] | None = None
    arabic_text: str | None = None

    @field_validator('rubric', mode='before')
    @classmethod
    def check_rubric(cls, value: Any) -> Any:
        return None if value is None else rubric_texts(value)


class SampleRow(Row):
    query_id: str = Field(pattern=QUERY_ID)
    hadith_id: int = Field(ge=1)
    weight: float = Field(1.0, gt=0)
    stratum: dict[str, Any] | None = None
    frame_source: str | None = None
    task: SampleTask | None = None
    is_overlap: bool = False
    is_pilot: bool = False


class KeyRow(Row):
    query_id: str = Field(pattern=QUERY_ID)
    hadith_id: int = Field(ge=1)


class AssignmentRow(Row):
    annotator: str = Field(min_length=1, max_length=64)
    query_id: str = Field(pattern=QUERY_ID)
    hadith_id: int = Field(ge=1)
    position: int | None = Field(None, ge=0)
