"""Run reviewed, deployment-bundled functions over authorized dataset snapshots."""

import csv
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Response
from pydantic import Field, TypeAdapter, model_validator

from .query.models import ColumnDefinition, DatasetSummary, FilterSpec, Identifier, Principal, QueryModel, QuerySpec, RowQuery
from .query.planner import InvalidQuery
from .query.service import QueryUnavailable
from .uploads import UploadError

SCRIPTS = Path(__file__).resolve().with_name("data_functions")
NULL = "__WAS_NULL__"
ROW_LIMIT = 1000
FILE_LIMIT = 2 * 1024 * 1024
Version = Annotated[str, Field(pattern=r"^[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}$")]


class Parameter(QueryModel):
    id: Identifier
    default: float
    minimum: float
    maximum: float


class FunctionInfo(QueryModel):
    id: Identifier
    version: Version
    runtime: Literal["python", "r"]
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=300)
    inputs: list[ColumnDefinition] = Field(min_length=1, max_length=12)
    outputs: list[ColumnDefinition] = Field(min_length=1, max_length=20)
    parameters: list[Parameter] = Field(default_factory=list, max_length=12)
    available: bool = True


class FunctionDefinition(FunctionInfo):
    script: str = Field(pattern=r"^[a-zA-Z0-9_]+\.(py|R)$", exclude=True)

    @model_validator(mode="after")
    def check_definition(self):
        for fields in (self.inputs, self.outputs, self.parameters):
            names = [field.id.casefold() for field in fields]
            if len(set(names)) != len(names) or "_was_row_id" in names:
                raise ValueError("Duplicate or reserved function field")
        if any(field.kind not in {"number", "integer", "boolean", "text"}
               for field in (*self.inputs, *self.outputs)):
            raise ValueError("Function fields must have scalar CSV types")
        if any(not field.minimum <= field.default <= field.maximum for field in self.parameters):
            raise ValueError("Invalid parameter bounds")
        if not self.script.endswith(".py" if self.runtime == "python" else ".R"):
            raise ValueError("Script does not match function runtime")
        return self


class FunctionRequest(QueryModel):
    version: Version
    dataset_id: Identifier
    inputs: dict[Identifier, Identifier] = Field(max_length=12)
    parameters: dict[Identifier, float] = Field(default_factory=dict, max_length=12)
    filters: list[FilterSpec] = Field(default_factory=list, max_length=16)


class FunctionFailure(Exception):
    pass


class FunctionRegistry:
    def __init__(self, *, timeout=15):
        definitions = TypeAdapter(list[FunctionDefinition]).validate_json((SCRIPTS / "registry.json").read_bytes())
        self.definitions = {(item.id, item.version): item for item in definitions}
        if len(definitions) != len(self.definitions):
            raise ValueError("Duplicate function ID and version")
        if any(not (SCRIPTS / item.script).is_file() for item in definitions):
            raise ValueError("Registered function script is missing")
        self.rscript = shutil.which("Rscript")
        self.timeout = timeout
        self.capacity = BoundedSemaphore(2)

    def run(self, function, records, parameters):
        with TemporaryDirectory(prefix="was-function-") as folder:
            root = Path(folder)
            with (root / "input.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow([field.id for field in function.inputs])
                writer.writerows(records)
            with (root / "parameters.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(parameters)
                writer.writerow(parameters.values())
            if (root / "input.csv").stat().st_size > FILE_LIMIT:
                raise InvalidQuery("Data function input exceeds 2 MiB")
            launch = [sys.executable, "-I", "-B"] if function.runtime == "python" else [self.rscript, "--vanilla"]
            env = {"PATH": os.defpath, "HOME": folder, "TMPDIR": folder, "TMP": folder, "TEMP": folder}
            if "SystemRoot" in os.environ:
                env["SystemRoot"] = os.environ["SystemRoot"]
            try:
                subprocess.run(
                    [*launch, str(SCRIPTS / function.script)], cwd=root, env=env, timeout=self.timeout, check=True,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            except (OSError, subprocess.SubprocessError):
                raise FunctionFailure from None
            try:
                output = root / "output.csv"
                if output.is_symlink() or not output.is_file() or output.stat().st_size > FILE_LIMIT:
                    raise ValueError
                with output.open(encoding="utf-8", newline="") as handle:
                    reader = csv.reader(handle, strict=True)
                    if next(reader, None) != [field.id for field in function.outputs]:
                        raise ValueError
                    rows = []
                    for raw in reader:
                        if len(rows) == ROW_LIMIT or len(raw) != len(function.outputs):
                            raise ValueError
                        rows.append(tuple(output_cell(value, field.kind)
                                          for value, field in zip(raw, function.outputs, strict=True)))
                return rows
            except (OSError, csv.Error, ValueError, OverflowError):
                raise FunctionFailure from None


def output_cell(raw, kind):
    if raw == NULL:
        return None
    if kind == "number":
        number = float(raw)
        if not math.isfinite(number):
            raise ValueError
        return number
    if kind == "integer":
        number = int(raw)
        if not -(2**63) <= number < 2**63:
            raise ValueError
        return number
    if kind == "boolean":
        value = raw.lower()
        if value not in {"true", "false"}:
            raise ValueError
        return value == "true"
    if len(raw) > 512 or "\x00" in raw:
        raise ValueError
    return raw


def add_function_routes(app, caller, catalog, queries, uploads, registry):
    Caller = Annotated[Principal, Depends(caller)]

    @app.get("/api/v1/data-functions", operation_id="listDataFunctions")
    def list_functions(_actor: Caller, response: Response) -> list[FunctionInfo]:
        response.headers["Cache-Control"] = "no-store"
        return [entry.model_copy(update={"available": entry.runtime == "python" or registry.rscript is not None})
                for entry in registry.definitions.values()]

    @app.post("/api/v1/data-functions/{identifier}/runs", operation_id="runDataFunction", status_code=201)
    def run_function(identifier: Identifier, request: FunctionRequest, actor: Caller,
                     response: Response) -> DatasetSummary:
        function = registry.definitions.get((identifier, request.version))
        grant = catalog(actor).get(request.dataset_id)
        if function is None or grant is None:
            raise HTTPException(404, "Function or dataset unavailable")
        if grant.engine != "duckdb":
            raise HTTPException(403, "Function results can be saved only from local snapshots")
        if function.runtime == "r" and registry.rscript is None:
            raise HTTPException(503, "R runtime unavailable")
        available = {field.id: field.kind for field in grant.summary.columns}
        if request.inputs.keys() != {field.id for field in function.inputs}:
            raise HTTPException(422, "Bind all declared function inputs")
        for field in function.inputs:
            source_kind = available.get(request.inputs[field.id])
            if source_kind != field.kind and (field.kind, source_kind) != ("number", "integer"):
                raise HTTPException(422, "Function input column or type is unavailable")
        if request.parameters.keys() - {param.id for param in function.parameters}:
            raise HTTPException(422, "Unknown function parameter")
        parameters = {p.id: request.parameters.get(p.id, p.default) for p in function.parameters}
        if any(not p.minimum <= parameters[p.id] <= p.maximum for p in function.parameters):
            raise HTTPException(422, "Function parameter is outside its declared bounds")
        if not registry.capacity.acquire(blocking=False):
            raise HTTPException(503, "Data function capacity exhausted")
        try:
            query = QuerySpec(dataset_id=request.dataset_id, aggregation="count_rows", filters=request.filters)
            result = queries.rows(grant, RowQuery(query=query, columns=list(dict.fromkeys(request.inputs.values())),
                                                limit=ROW_LIMIT))
            if result.truncated or not result.rows:
                raise InvalidQuery("Data functions need between 1 and 1,000 input rows")
            records = []
            for row in result.rows:
                values = tuple(row.values[request.inputs[field.id]] for field in function.inputs)
                if any(isinstance(value, str) and (value == NULL or "\x00" in value) for value in values):
                    raise InvalidQuery("Data function input contains an unsupported value")
                records.append(tuple(NULL if value is None else value for value in values))
            rows = registry.run(function, records, parameters)
            dataset = uploads.publish_function_result(
                actor, request.dataset_id, function.id, function.version, function.title, function.outputs, rows,
            )
        except InvalidQuery as error:
            raise HTTPException(422, str(error)) from None
        except QueryUnavailable:
            raise HTTPException(503, "Function input query unavailable") from None
        except (FunctionFailure, UploadError):
            raise HTTPException(422, "Function failed or returned an invalid result") from None
        finally:
            registry.capacity.release()
        response.headers["Cache-Control"] = "no-store"
        return dataset
