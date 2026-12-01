from __future__ import annotations

import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

MAX_TEXT_CHARS = 500
DEFAULT_PORT = 8765
DEFAULT_CAMEL_ROOT = Path(__file__).parent / "vendor" / "camel_parser"


class ParserError(RuntimeError):
    pass


class ParseRequest(BaseModel):
    text: str


def _feature_value(features: str, key: str) -> str | None:
    for part in features.split("|"):
        name, _, value = part.partition("=")
        if name == key and value and value not in {"na", "_"}:
            return value
    return None


def install_parser_cache(biaff_parser, parser) -> None:
    biaff_parser.enable_multiroot_decoding(parser)

    def cached_parse(conll_path_or_parsed_tuples, parse_model, multiroot=True):
        return parser.predict(
            conll_path_or_parsed_tuples,
            verbose=False,
            tree=True,
            proj=True,
        )

    biaff_parser.parse = cached_parse


def _row_to_token(row, sentence_index: int) -> dict:
    if len(row) < 8:
        raise ParserError("CamelParser returned a malformed token row")
    features = str(row[5])
    pos = _feature_value(features, "ud") or str(row[4])
    dep_label = str(row[7])
    if dep_label in {"---", "--", "_"}:
        dep_label = "ROOT"
    return {
        "surface_form": str(row[1]),
        "lemma": str(row[2]),
        "pos": pos,
        "dep_label": dep_label,
        "head": int(row[6]),
        "features": features,
        "sentence_index": sentence_index,
    }


class NahwParserAdapter:
    parser_name = "camelparser2.0"

    def __init__(self, camel_root: Path | None = None):
        self.camel_root = Path(camel_root or DEFAULT_CAMEL_ROOT)
        self._lock = threading.Lock()
        self._parse_text = None
        self._text_params = None
        self._load()

    def _load(self) -> None:
        root = self.camel_root
        if not (root / "src").is_dir():
            raise ParserError(f"CamelParser is not installed at {root}; run setup.sh")

        sys.path.insert(0, str(root))
        try:
            from pandas import read_csv
            from supar import Parser
            from camel_tools.utils.charmap import CharMapper

            from src.classes import TextParams
            from src.data_preparation import get_tagset, parse_text
            from src.dependency_parser import biaff_parser
            from src.initialize_disambiguator.disambiguator_interface import get_disambiguator
            from src.utils.model_downloader import get_model_name
        except Exception as exc:
            raise ParserError(f"CamelParser imports failed: {exc}") from exc

        try:
            model_name = get_model_name("catib", model_path=root / "models")
            clitic_feats = read_csv(root / "data" / "clitic_feats.csv")
            clitic_feats = clitic_feats.astype(str).astype(object)
            disambiguator = get_disambiguator("mle", "r13")
            arclean = CharMapper.builtin_mapper("arclean")
            dependency_parser = Parser.load(str(root / "models" / model_name))
            install_parser_cache(biaff_parser, dependency_parser)
        except Exception as exc:
            raise ParserError(f"CamelParser initialisation failed: {exc}") from exc

        self._text_params = TextParams(
            [],
            root / "models" / model_name,
            arclean,
            disambiguator,
            clitic_feats,
            get_tagset("catib"),
            "",
        )
        self._parse_text = parse_text

    def parse(self, text: str) -> list[dict]:
        with self._lock:
            try:
                params = self._text_params.__class__(
                    [text],
                    self._text_params.parse_model_path,
                    self._text_params.arclean,
                    self._text_params.disambiguator_param,
                    self._text_params.clitic_feats_df,
                    self._text_params.tagset,
                    self._text_params.morphology_db_type,
                )
                trees = self._parse_text("text", params, multiroot=True)
            except Exception as exc:
                raise ParserError(f"CamelParser failed: {exc}") from exc

        tokens: list[dict] = []
        for sentence_index, sentence in enumerate(trees):
            for row in sentence:
                tokens.append(_row_to_token(row, sentence_index))
        if not tokens:
            raise ParserError("CamelParser returned no tokens")
        return tokens


_ADAPTER: NahwParserAdapter | None = None
_ADAPTER_LOCK = threading.Lock()


def get_adapter() -> NahwParserAdapter:
    global _ADAPTER
    if _ADAPTER is None:
        with _ADAPTER_LOCK:
            if _ADAPTER is None:
                _ADAPTER = NahwParserAdapter()
    return _ADAPTER


def create_app(adapter: NahwParserAdapter | None = None, warmup: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if warmup and app.state.adapter is None:
            try:
                app.state.adapter = get_adapter()
            except Exception as exc:
                app.state.load_error = str(exc)
        yield

    app = FastAPI(title="Jawhar Nahw Parser", lifespan=lifespan)
    app.state.adapter = adapter
    app.state.load_error = None
    app.state.lock = threading.Lock()

    @app.get("/health")
    def health() -> dict:
        loaded = app.state.adapter is not None
        return {
            "status": "ok",
            "parser": NahwParserAdapter.parser_name,
            "loaded": loaded,
            "error": app.state.load_error,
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

        if not tokens:
            raise HTTPException(status_code=502, detail="parser returned no tokens")
        return {"parser": active.parser_name, "tokens": tokens}

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=DEFAULT_PORT)
