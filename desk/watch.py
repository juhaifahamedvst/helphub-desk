"""One trace for each ticket, through all five programs.

The team starts a span. The MCP client writes its number into each call, and the counters go on
with it. Nobody has to pass it along by hand. Here, each program writes its spans into a file.
"""

import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

from desk.settings import settings


class IntoAFile(SpanExporter):
    def __init__(self, program: str) -> None:
        self.file = Path(settings().traces) / f"{program}.jsonl"
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.program = program

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        with self.file.open("a", encoding="utf-8") as out:
            for span in spans:
                print(json.dumps(self.line(span), ensure_ascii=False), file=out)
        return SpanExportResult.SUCCESS

    def line(self, span: ReadableSpan) -> dict[str, Any]:
        start, end = span.start_time or 0, span.end_time or 0
        return {
            "trace": f"{span.context.trace_id:032x}" if span.context else "",
            "program": self.program,
            "step": span.name,
            "start": start / 1e9,
            "seconds": round((end - start) / 1e9, 3),
            "about": {k: v for k, v in (span.attributes or {}).items() if "." not in k},
        }


def start(program: str) -> None:
    provider = TracerProvider(resource=Resource.create({"service.name": program}))
    provider.add_span_processor(SimpleSpanProcessor(IntoAFile(program)))
    trace.set_tracer_provider(provider)


@contextmanager
def step(name: str, **about: str | int) -> Iterator[trace.Span]:
    with trace.get_tracer("helphub-desk").start_as_current_span(name, attributes=about) as span:
        yield span
