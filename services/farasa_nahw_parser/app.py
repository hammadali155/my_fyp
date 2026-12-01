from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

MAX_TEXT_CHARS = 500
DEFAULT_PORT = 8766
DEFAULT_JAR_PATH = Path(__file__).parent / "dist" / "RBGParserWrapper.jar"
DEFAULT_TIMEOUT_SECONDS = 60.0

ENV_JAR_PATH = "FARASA_JAR_PATH"
ENV_JAVA_BIN = "JAVA_BIN"
ENV_TIMEOUT_SECONDS = "FARASA_TIMEOUT_SECONDS"
ENV_WORK_DIR = "FARASA_WORK_DIR"

_EMPTY_VALUES = frozenset({"", "_"})


class ParserError(RuntimeError):
    pass


class ParseRequest(BaseModel):
    text: str


def _is_int(value: str) -> bool:
    try:
        int(value)
        return True
    except (TypeError, ValueError):
        return False


def _clean(value: str) -> str | None:
    value = value.strip()
    return value if value not in _EMPTY_VALUES else None


def _timeout_from_env() -> float:
    raw = os.environ.get(ENV_TIMEOUT_SECONDS)
    if not raw:
        return DEFAULT_TIMEOUT_SECONDS
    try:
        return float(raw)
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS


def _token_from_row(fields: list[str], sentence_index: int) -> dict:
    n = len(fields)
    surface_form = fields[1].strip()
    if not surface_form:
        raise ParserError("Farasa returned a malformed token row (empty FORM)")
    cpostag = fields[3].strip()
    postag = fields[4].strip()
    pos = _clean(postag) or _clean(cpostag) or "_"

    if n >= 8 and _is_int(fields[6]):
        raw_feats = [fields[5].strip()]
        head_field = fields[6].strip()
        dep_label = fields[7].strip()
    elif n >= 10 and _is_int(fields[8]) and not _is_int(fields[6]):
        raw_feats = [part.strip() for part in fields[5:8]]
        head_field = fields[8].strip()
        dep_label = fields[9].strip()
    else:
        raise ParserError(f"Farasa returned a malformed token row: {fields!r}")

    if not _is_int(fields[0].strip()):
        raise ParserError(f"Farasa returned a malformed token id: {fields[0]!r}")
    if not _is_int(head_field):
        raise ParserError(f"Farasa returned a malformed HEAD value: {head_field!r}")
    if not dep_label:
        raise ParserError("Farasa returned a malformed token row (empty DEPREL)")

    features = "|".join(part for part in raw_feats if part not in _EMPTY_VALUES) or None

    return {
        "surface_form": surface_form,
        "lemma": _clean(fields[2]),
        "pos": pos,
        "dep_label": dep_label,
        "head": int(head_field),
        "features": features,
        "sentence_index": sentence_index,
    }


class FarasaParserAdapter:
    parser_name = "farasa"

    def __init__(
        self,
        jar_path: Path | None = None,
        java_bin: str = "java",
        work_dir: Path | None = None,
    ):
        resolved_jar = jar_path or os.environ.get(ENV_JAR_PATH) or DEFAULT_JAR_PATH
        self.jar_path = Path(resolved_jar)
        self.java_bin = java_bin
        self.work_dir = Path(work_dir) if work_dir is not None else (
            Path(os.environ[ENV_WORK_DIR]) if os.environ.get(ENV_WORK_DIR) else None
        )
        self.timeout_seconds = _timeout_from_env()
        self._lock = threading.Lock()

    def _tokens_from_conllx(self, conllx: str) -> list[dict]:
        tokens: list[dict] = []
        sentence_index = 0
        sentence_open = False
        for raw_line in conllx.splitlines():
            line = raw_line.strip()
            if not line:
                if sentence_open:
                    sentence_index += 1
                    sentence_open = False
                continue
            if line.startswith("#"):
                continue
            fields = line.split("\t") if "\t" in line else line.split()
            if len(fields) < 8:
                raise ParserError(f"Farasa returned a malformed token row: {line!r}")
            tokens.append(_token_from_row(fields, sentence_index))
            sentence_open = True
        if not tokens:
            raise ParserError("Farasa returned no tokens")
        return tokens

    def check_ready(self) -> None:
        if not self.jar_path.is_file():
            raise ParserError(f"Farasa parser jar not found at {self.jar_path}; see README.md for required downloads")
        java = self.java_bin
        if shutil.which(java) is None and not Path(java).is_file():
            raise ParserError(f"Java binary not found: {java}")

    def parse(self, text: str) -> list[dict]:
        text = text.strip()
        if not text:
            raise ParserError("text must not be empty")
        self.check_ready()

        with self._lock:
            try:
                with tempfile.TemporaryDirectory(prefix="farasa-nahw-") as tmp:
                    tmp_path = Path(tmp)
                    in_path = tmp_path / "input.txt"
                    out_path = tmp_path / "output.conll"
                    in_path.write_text(text + "\n", encoding="utf-8")
                    command = [
                        self.java_bin,
                        "-jar",
                        str(self.jar_path),
                        "-i",
                        str(in_path),
                        "-o",
                        str(out_path),
                    ]
                    try:
                        completed = subprocess.run(
                            command,
                            capture_output=True,
                            text=True,
                            timeout=self.timeout_seconds,
                            cwd=str(self.work_dir) if self.work_dir is not None else None,
                            check=False,
                        )
                    except subprocess.TimeoutExpired as exc:
                        raise ParserError(
                            f"RBGParserWrapper timed out after {self.timeout_seconds} seconds"
                        ) from exc
                    except OSError as exc:
                        raise ParserError(f"failed to start Java ({self.java_bin}): {exc}") from exc

                    if completed.returncode != 0:
                        detail = (completed.stderr or completed.stdout or "").strip()
                        raise ParserError(
                            f"RBGParserWrapper exited with code {completed.returncode}"
                            + (f": {detail[:500]}" if detail else "")
                        )
                    if not out_path.is_file():
                        raise ParserError(f"RBGParserWrapper did not write output file {out_path}")
                    conllx = out_path.read_text(encoding="utf-8", errors="replace")
            except ParserError:
                raise
            except OSError as exc:
                raise ParserError(f"Farasa parser I/O failed: {exc}") from exc

        tokens = self._tokens_from_conllx(conllx)
        if not tokens:
            raise ParserError("Farasa returned no tokens")
        return tokens


_ADAPTER: FarasaParserAdapter | None = None
_ADAPTER_LOCK = threading.Lock()


def get_adapter() -> FarasaParserAdapter:
    global _ADAPTER
    if _ADAPTER is None:
        with _ADAPTER_LOCK:
            if _ADAPTER is None:
                _ADAPTER = FarasaParserAdapter(
                    jar_path=os.environ.get(ENV_JAR_PATH) or None,
                    java_bin=os.environ.get(ENV_JAVA_BIN, "java"),
                    work_dir=os.environ.get(ENV_WORK_DIR) or None,
                )
    return _ADAPTER


def create_app(adapter: FarasaParserAdapter | None = None, warmup: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if warmup and app.state.adapter is None:
            try:
                active = get_adapter()
                app.state.adapter = active
                active.check_ready()
                app.state.load_error = None
            except Exception as exc:
                app.state.load_error = str(exc)
        yield

    app = FastAPI(title="Jawhar Farasa Nahw Parser", lifespan=lifespan)
    app.state.adapter = adapter
    app.state.load_error = None
    app.state.lock = threading.Lock()

    @app.get("/health")
    def health() -> dict:
        active = app.state.adapter
        loaded = False
        error = app.state.load_error
        if active is not None:
            check_ready = getattr(active, "check_ready", None)
            try:
                if callable(check_ready):
                    check_ready()
                loaded = True
                error = None
            except Exception as exc:
                loaded = False
                error = str(exc)
        return {
            "status": "ok",
            "parser": FarasaParserAdapter.parser_name,
            "loaded": loaded,
            "error": error,
        }

    @app.post("/parse")
    def parse(request: ParseRequest) -> dict:
        text = request.text.strip()
        if not text:
            raise HTTPException(status_code=422, detail="text must not be empty")
        if len(text) > MAX_TEXT_CHARS:
            raise HTTPException(
                status_code=422,
                detail=f"text must be at most {MAX_TEXT_CHARS} characters",
            )

        try:
            with app.state.lock:
                active = app.state.adapter or get_adapter()
                app.state.adapter = active
                tokens = active.parse(text)
        except ParserError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Farasa parser failed: {exc}") from exc

        if not tokens:
            raise HTTPException(status_code=502, detail="parser returned no tokens")
        return {"parser": active.parser_name, "tokens": tokens}

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=DEFAULT_PORT)
