"""Single-host, immutable, owner-scoped file datasets."""

import hashlib
import json
import os
from datetime import UTC, datetime
import re
from contextlib import closing
from pathlib import Path
from shutil import disk_usage
from tempfile import NamedTemporaryFile, TemporaryDirectory
from threading import BoundedSemaphore
from urllib.parse import unquote
from typing import Literal
from uuid import uuid4

import duckdb
from fastapi import Depends, Header, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from .query.models import ColumnDefinition, DatasetGrant, DatasetLineage, DatasetSummary, FilterSpec, Identifier, Kind, QueryModel, QuerySpec
from .query.planner import InvalidQuery, QuerySource, duckdb_identifier
from .operations import LOGGER
from .refresh import RefreshHistory, RefreshRun

MAX_BYTES = 20 * 1024 * 1024
MAX_ROWS = 100_000
ROW_ID = "_was_row_id"


class TypeEdit(QueryModel):
    column: Identifier
    kind: Kind


class Transformation(QueryModel):
    left: Identifier
    right: Identifier
    operation: Literal["inner", "left", "union_all"]
    left_key: Identifier | None = None
    right_key: Identifier | None = None


class SnapshotTransform(QueryModel):
    columns: list[Identifier] | None = None
    filters: list[FilterSpec] | None = None


class UploadError(Exception):
    pass


def upload_connection():
    return duckdb.connect(config={
        "threads": "1", "memory_limit": "256MB", "max_temp_directory_size": "128MB",
        "autoload_known_extensions": "false", "autoinstall_known_extensions": "false",
    })


def normalized_columns(names):
    used = {ROW_ID}
    for index, name in enumerate(names, 1):
        base = re.sub("[^a-zA-Z0-9_]", "_", name).strip("_")[:56] or f"column_{index}"
        if base[0].isdigit():
            base = "c_" + base
        candidate = base
        counter = 1
        while candidate.lower() in used:
            counter += 1
            candidate = f"{base}_{counter}"
        used.add(candidate.lower())
        yield candidate


def normalized_kind(data_type):
    text = str(data_type)
    if text == "BOOLEAN":
        return "boolean", None
    if text == "DATE":
        return "date", None
    if text in {"TINYINT", "SMALLINT", "INTEGER", "BIGINT", "UTINYINT", "USMALLINT", "UINTEGER"}:
        return "integer", None
    if text in {"DOUBLE", "FLOAT"} or text.startswith("DECIMAL("):
        return "number", None
    return "text", "VARCHAR"


class UploadStore:
    def __init__(self, root, *, min_free_bytes=64 * 1024 * 1024):
        if min_free_bytes < 0:
            raise ValueError("Upload free-space budget must be non-negative")
        self.root = Path(root)
        self.min_free_bytes = min_free_bytes
        self.admission = BoundedSemaphore(2)

    def probe(self):
        if not self.root.is_dir():
            raise OSError("Upload volume is unavailable")
        if disk_usage(self.root).free < self.min_free_bytes:
            raise OSError("Upload volume is low on space")
        with NamedTemporaryFile(dir=self.root, prefix=".ready-") as marker:
            marker.write(b"ready")
            marker.flush()

    def owner_directory(self, owner):
        identity = json.dumps([owner.issuer, owner.subject], ensure_ascii=False)
        return self.root / hashlib.sha256(identity.encode("utf-8")).hexdigest()

    def grants(self, owner):
        result = {}
        for descriptor in self.owner_directory(owner).glob("upload_*/dataset.json"):
            grant = self._grant(descriptor)
            result[grant.summary.id] = grant
        return result

    @staticmethod
    def _grant(descriptor):
        summary = DatasetSummary.model_validate_json(descriptor.read_text(encoding="utf-8"))
        return DatasetGrant(summary, ("uploaded_data",), "duckdb", "owner-1", summary.id,
                            row_id=ROW_ID, parquet_path=str(descriptor.with_name("data.parquet")))

    def add(self, owner, title, file_format, path, refresh=None, run=None):
        previous = self.owned_grant(owner, refresh).summary if refresh else None

        def build(identifier, staging):
            summary = self.normalize(identifier, title, file_format, path, staging)
            if previous is None:
                return summary
            if {column.id: column.kind for column in previous.columns} != {column.id: column.kind for column in summary.columns}:
                raise UploadError("Refresh requires the same column names and types")
            return summary.model_copy(update={
                "lineage": DatasetLineage(operation="refresh", inputs=[previous.id]),
                "refresh_family_id": self.refresh_family(owner, previous),
                "refresh_run_id": run.id if run else None,
            })

        return self._publish(owner, build)

    def publish_function_result(self, owner, source, function_id, version, title, columns, rows):
        types = {"text": "VARCHAR", "integer": "BIGINT", "number": "DOUBLE", "boolean": "BOOLEAN"}
        fields = ", ".join(f"{duckdb_identifier(column.id)} {types[column.kind]}" for column in columns)
        placeholders = ", ".join("?" for _ in range(len(columns) + 1))

        def build(identifier, staging):
            with closing(upload_connection()) as connection:
                connection.execute(f"CREATE TABLE result_data ({ROW_ID} BIGINT, {fields})")
                if rows:
                    connection.executemany(
                        f"INSERT INTO result_data VALUES ({placeholders})",
                        [(index, *row) for index, row in enumerate(rows, start=1)],
                    )
                connection.table("result_data").write_parquet(str(staging / "data.parquet"))
            return DatasetSummary(
                id=identifier, title=title, columns=columns, marking_available=True, type_editable=True,
                lineage=DatasetLineage(operation="data_function", inputs=[source],
                                       function_id=function_id, function_version=version),
            )

        return self._publish(owner, build)

    def owned_grant(self, owner, identifier):
        if not re.fullmatch(r"upload_[0-9a-f]{32}", identifier):
            raise FileNotFoundError
        path = self.owner_directory(owner) / identifier / "dataset.json"
        if not path.is_file():
            raise FileNotFoundError
        return self._grant(path)

    def refresh_family(self, owner, summary):
        visited = {summary.id}
        while summary.refresh_family_id is None and summary.lineage and summary.lineage.operation == "refresh":
            parent = summary.lineage.inputs[0]
            if parent in visited:
                raise UploadError("Invalid refresh lineage")
            visited.add(parent)
            summary = self.owned_grant(owner, parent).summary
        return summary.refresh_family_id or summary.id

    def start_refresh(self, owner, identifier):
        summary = self.owned_grant(owner, identifier).summary
        family = self.refresh_family(owner, summary)
        run = RefreshRun(id=uuid4(), source_id=identifier, started_at=datetime.now(UTC))
        self._write_run(owner, family, run)
        return family, run

    def _write_run(self, owner, family, run):
        folder = self.owner_directory(owner) / "refresh-runs" / family
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".run-", dir=folder) as folder_name:
            staged = Path(folder_name) / "run.json"
            staged.write_text(run.model_dump_json(), encoding="utf-8")
            staged.replace(folder / f"{run.id}.json")

    def finish_refresh(self, owner, attempt, status, snapshot=None):
        family, run = attempt
        try:
            self._write_run(owner, family, run.model_copy(update={
                "status": status, "finished_at": snapshot.published_at if snapshot else datetime.now(UTC),
                "snapshot_id": snapshot.id if snapshot else None,
            }))
        except OSError:
            # A published descriptor carries the successful run ID for recovery.
            LOGGER.warning('{"event":"refresh_history_write_failed"}')

    def refresh_history(self, owner, identifier):
        summary = self.owned_grant(owner, identifier).summary
        family = self.refresh_family(owner, summary)
        folder = self.owner_directory(owner) / "refresh-runs" / family
        runs = []
        published = {item.refresh_run_id: item for grant in self.grants(owner).values()
                     if (item := grant.summary).refresh_run_id and item.refresh_family_id == family}
        latest_success = None
        for entry in folder.glob("*.json"):
            run = RefreshRun.model_validate_json(entry.read_text(encoding="utf-8"))
            if run.status == "started" and run.id in published:
                snapshot = published[run.id]
                run = run.model_copy(update={"status": "succeeded", "finished_at": snapshot.published_at,
                                             "snapshot_id": snapshot.id})
            runs.append(run)
            if run.status == "succeeded" and (latest_success is None or run.finished_at > latest_success.finished_at):
                latest_success = run
        runs.sort(key=lambda run: run.started_at, reverse=True)
        return RefreshHistory(current_snapshot_id=summary.id, published_at=summary.published_at,
                              latest_success=latest_success, runs=runs[:20])

    def edit_type(self, owner, identifier, edit):
        grant = self.owned_grant(owner, identifier)
        column = next((column for column in grant.summary.columns if column.id == edit.column), None)
        if column is None:
            raise UploadError("Unknown column")
        if column.kind == edit.kind:
            return grant.summary
        return self._publish(owner, lambda snapshot, staging: self.convert(snapshot, grant, edit, staging))

    def transform(self, owner, spec):
        left, right = self.owned_grant(owner, spec.left), self.owned_grant(owner, spec.right)
        return self._publish(owner, lambda identifier, staging:
                             self.combine(identifier, left, right, spec, staging))

    def _publish(self, owner, build):
        folder = self.owner_directory(owner)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        folder.mkdir(exist_ok=True, mode=0o700)
        identifier = "upload_" + uuid4().hex
        with TemporaryDirectory(prefix=".upload-", dir=folder) as temporary:
            staging = Path(temporary) / identifier
            staging.mkdir()
            try:
                summary = build(identifier, staging)
            except duckdb.Error:
                raise UploadError("Invalid dataset or conversion") from None
            if (staging / "data.parquet").stat().st_size > 2 * MAX_BYTES:
                raise UploadError("Normalized file exceeds the storage limit")
            metadata = {"published_at": datetime.now(UTC)}
            if summary.lineage is None or summary.lineage.operation != "refresh":
                metadata.update(refresh_family_id=None, refresh_run_id=None)
            summary = summary.model_copy(update=metadata)
            (staging / "dataset.json").write_text(summary.model_dump_json(), encoding="utf-8")
            staging.rename(folder / identifier)
        return summary

    @staticmethod
    def normalize(identifier, title, file_format, path, staging):
        with closing(upload_connection()) as connection:
            if file_format == "parquet":
                with path.open("rb") as source:
                    if source.read(4) != b"PAR1":
                        raise UploadError("Invalid Parquet header")
                source = connection.from_parquet(str(path))
            else:
                source = connection.read_csv(str(path), delimiter="\t" if file_format == "tsv" else ",",
                                             header=True, strict_mode=True)
            if not source.columns or len(source.columns) > 100:
                raise UploadError("Dataset must contain 1–100 columns")
            projections, columns = [], []
            for raw, name, data_type in zip(source.columns, normalized_columns(source.columns),
                                             source.types, strict=True):
                field = '"' + raw.replace('"', '""') + '"'
                kind, cast = normalized_kind(data_type)
                if cast:
                    field = f"CAST({field} AS {cast})"
                projections.append(f"{field} AS {duckdb_identifier(name)}")
                columns.append(ColumnDefinition(id=name, kind=kind))
            source.limit(MAX_ROWS + 1).project(", ".join(projections)).create("staged_data")
            if connection.execute("SELECT COUNT(*) FROM staged_data").fetchone()[0] > MAX_ROWS:
                raise UploadError("Dataset exceeds 100,000 rows")
            connection.sql(f"SELECT ROW_NUMBER() OVER () AS {ROW_ID}, * FROM staged_data").write_parquet(
                str(staging / "data.parquet")
            )
        return DatasetSummary(id=identifier, title=title, columns=columns, marking_available=True,
                              type_editable=True)

    @staticmethod
    def convert(identifier, grant, edit, staging):
        type_names = {"text": "VARCHAR", "integer": "BIGINT", "number": "DOUBLE",
                      "date": "DATE", "boolean": "BOOLEAN"}
        fields = [duckdb_identifier(ROW_ID)]
        columns = []
        for column in grant.summary.columns:
            field = duckdb_identifier(column.id)
            if column.id == edit.column:
                fields.append(f"CAST({field} AS {type_names[edit.kind]}) AS {field}")
                columns.append(column.model_copy(update={"kind": edit.kind}))
            else:
                fields.append(field)
                columns.append(column)
        with closing(upload_connection()) as connection:
            connection.from_parquet(grant.parquet_path).project(", ".join(fields)).write_parquet(
                str(staging / "data.parquet")
            )
        return grant.summary.model_copy(update={"id": identifier, "columns": columns,
                                             "title": grant.summary.title[:107] + " (converted)",
                                             "lineage": DatasetLineage(operation="convert", inputs=[grant.summary.id])})

    def derive(self, owner, identifier, spec):
        grant = self.owned_grant(owner, identifier)
        if (spec.columns is None) == (spec.filters is None):
            raise UploadError("Choose one filter or projection operation")
        if spec.filters is not None and not 1 <= len(spec.filters) <= 16:
            raise UploadError("Snapshot requires one to sixteen filters")
        available = {column.id: column for column in grant.summary.columns}
        names = list(available) if spec.columns is None else spec.columns
        if not 1 <= len(names) <= len(available) or len(set(names)) != len(names) or any(name not in available for name in names):
            raise UploadError("Choose distinct source columns")
        operation = "filter" if spec.filters is not None else "project"

        def build(snapshot, staging):
            query = QuerySpec(dataset_id=identifier, aggregation="count_rows", filters=spec.filters or [])
            source = QuerySource(query, grant, duckdb_identifier)
            fields = ", ".join(map(duckdb_identifier, [ROW_ID, *names]))
            with closing(upload_connection()) as connection:
                connection.from_parquet(grant.parquet_path).create_view(grant.table[0])
                connection.sql(f"SELECT {fields} FROM {source.table}{source.where()}",
                               params=source.parameters).write_parquet(str(staging / "data.parquet"))
            return grant.summary.model_copy(update={
                "id": snapshot, "title": f"{grant.summary.title[:108]} ({operation})",
                "columns": [available[name] for name in names],
                "lineage": DatasetLineage(operation=operation, inputs=[identifier]),
            })

        return self._publish(owner, build)

    @staticmethod
    def combine(identifier, left, right, spec, staging):
        quote = duckdb_identifier
        left_columns, right_columns = left.summary.columns, right.summary.columns
        outputs = left_columns.copy()
        if spec.operation == "union_all":
            if left_columns != right_columns:
                raise UploadError("Union needs matching column names, order and types")
            fields = ", ".join(quote(column.id) for column in left_columns)
            statement = f"SELECT {fields} FROM left_input UNION ALL SELECT {fields} FROM right_input"
        else:
            left_key = next((column for column in left_columns if column.id == spec.left_key), None)
            right_key = next((column for column in right_columns if column.id == spec.right_key), None)
            if left_key is None or right_key is None or left_key.kind != right_key.kind:
                raise UploadError("Join keys must exist and have matching types")
            fields = [f"l.{quote(column.id)}" for column in left_columns]
            aliases = list(normalized_columns([column.id for column in left_columns] +
                                               ["right_" + column.id for column in right_columns]))
            for column, alias in zip(right_columns, aliases[len(left_columns):], strict=True):
                fields.append(f"r.{quote(column.id)} AS {quote(alias)}")
                outputs.append(column.model_copy(update={"id": alias}))
            join = "LEFT JOIN" if spec.operation == "left" else "INNER JOIN"
            statement = (f"SELECT {', '.join(fields)} FROM left_input l {join} right_input r "
                         f"ON l.{quote(left_key.id)} = r.{quote(right_key.id)}")
            if len(outputs) > 100:
                raise UploadError("Result exceeds 100 columns")
        with closing(upload_connection()) as connection:
            connection.from_parquet(left.parquet_path).create_view("left_input")
            connection.from_parquet(right.parquet_path).create_view("right_input")
            connection.sql(statement).limit(MAX_ROWS + 1).create("combined_data")
            if connection.execute("SELECT COUNT(*) FROM combined_data").fetchone()[0] > MAX_ROWS:
                raise UploadError("Result exceeds 100,000 rows")
            connection.sql(f"SELECT ROW_NUMBER() OVER () AS {ROW_ID}, * FROM combined_data").write_parquet(
                str(staging / "data.parquet")
            )
        return DatasetSummary(
            id=identifier, title=f"{left.summary.title[:45]} {spec.operation} {right.summary.title[:45]}",
            columns=outputs, marking_available=True, type_editable=True,
            lineage=DatasetLineage(operation=spec.operation, inputs=[left.summary.id, right.summary.id]),
        )


def configured_uploads():
    root = os.environ.get("WAS_UPLOAD_ROOT")
    return UploadStore(root, min_free_bytes=int(os.environ.get("WAS_UPLOAD_MIN_FREE_BYTES", 64 * 1024 * 1024))) if root else None


def add_upload_routes(app, caller, uploads):
    from typing import Annotated
    from .query.models import Principal

    @app.post("/api/v1/datasets/upload", status_code=201, operation_id="uploadDataset")
    async def upload(
        request: Request, response: Response, owner: Annotated[Principal, Depends(caller)],
        x_dataset_name: Annotated[str, Header(max_length=1500)],
        x_dataset_format: Annotated[str, Header()],
        x_refresh_dataset: Annotated[Identifier | None, Header()] = None,
    ) -> DatasetSummary:
        title = unquote(x_dataset_name).strip()
        if x_dataset_format not in {"csv", "tsv", "parquet"} or not 1 <= len(title) <= 120:
            raise HTTPException(422, "Invalid dataset name or format")
        if not uploads.admission.acquire(blocking=False):
            raise HTTPException(503, "Upload capacity exhausted")
        attempt = None
        try:
            if x_refresh_dataset:
                try:
                    attempt = await run_in_threadpool(uploads.start_refresh, owner, x_refresh_dataset)
                except FileNotFoundError:
                    raise HTTPException(404, "Dataset unavailable") from None
                except OSError:
                    raise HTTPException(503, "Refresh history is unavailable") from None
            with TemporaryDirectory(prefix="was-input-") as folder:
                path = Path(folder) / "upload"
                size = 0
                with path.open("wb") as file:
                    async for chunk in request.stream():
                        size += len(chunk)
                        if size > MAX_BYTES:
                            raise HTTPException(413, "Dataset exceeds 20 MiB")
                        file.write(chunk)
                if not size:
                    raise HTTPException(422, "Dataset is empty")
                try:
                    dataset = await run_in_threadpool(
                        uploads.add, owner, title, x_dataset_format, path, x_refresh_dataset, attempt[1] if attempt else None,
                    )
                except FileNotFoundError:
                    raise HTTPException(404, "Dataset unavailable") from None
                except UploadError as error:
                    raise HTTPException(422, str(error)) from None
            if attempt:
                await run_in_threadpool(uploads.finish_refresh, owner, attempt, "succeeded", dataset)
            response.headers["Cache-Control"] = "no-store"
            return dataset
        except HTTPException as error:
            if attempt:
                status = "rejected" if 400 <= error.status_code < 500 else "failed"
                await run_in_threadpool(uploads.finish_refresh, owner, attempt, status)
            raise
        except Exception:
            if attempt:
                await run_in_threadpool(uploads.finish_refresh, owner, attempt, "failed")
            raise
        finally:
            uploads.admission.release()


    @app.get("/api/v1/datasets/{identifier}/refresh-history", operation_id="getRefreshHistory")
    def get_refresh_history(identifier: Identifier, response: Response,
                            owner: Annotated[Principal, Depends(caller)]) -> RefreshHistory:
        try:
            history = uploads.refresh_history(owner, identifier)
        except FileNotFoundError:
            raise HTTPException(404, "Dataset unavailable") from None
        response.headers["Cache-Control"] = "no-store"
        return history


    @app.post("/api/v1/datasets/{identifier}/type", status_code=201, operation_id="editColumnType")
    def edit_column_type(identifier: Identifier, edit: TypeEdit, response: Response,
                         owner: Annotated[Principal, Depends(caller)]) -> DatasetSummary:
        if not uploads.admission.acquire(blocking=False):
            raise HTTPException(503, "Upload capacity exhausted")
        try:
            result = uploads.edit_type(owner, identifier, edit)
        except FileNotFoundError:
            raise HTTPException(404, "Dataset unavailable") from None
        except UploadError as error:
            raise HTTPException(422, str(error)) from None
        finally:
            uploads.admission.release()
        response.headers["Cache-Control"] = "no-store"
        return result


    @app.post("/api/v1/datasets/transform", status_code=201, operation_id="transformDatasets")
    def transform_datasets(spec: Transformation, response: Response,
                           owner: Annotated[Principal, Depends(caller)]) -> DatasetSummary:
        if not uploads.admission.acquire(blocking=False):
            raise HTTPException(503, "Transformation capacity exhausted")
        try:
            dataset = uploads.transform(owner, spec)
        except FileNotFoundError:
            raise HTTPException(404, "Dataset unavailable") from None
        except UploadError as error:
            raise HTTPException(422, str(error)) from None
        finally:
            uploads.admission.release()
        response.headers["Cache-Control"] = "no-store"
        return dataset


    @app.post("/api/v1/datasets/{identifier}/snapshots", status_code=201, operation_id="deriveDataset")
    def derive_dataset(identifier: Identifier, spec: SnapshotTransform, response: Response,
                       owner: Annotated[Principal, Depends(caller)]) -> DatasetSummary:
        if not uploads.admission.acquire(blocking=False):
            raise HTTPException(503, "Transformation capacity exhausted")
        try:
            result = uploads.derive(owner, identifier, spec)
        except FileNotFoundError:
            raise HTTPException(404, "Dataset unavailable") from None
        except (UploadError, InvalidQuery) as error:
            raise HTTPException(422, str(error)) from None
        finally:
            uploads.admission.release()
        response.headers["Cache-Control"] = "no-store"
        return result
