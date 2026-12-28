"""Local CSV/JSON/Parquet payload reader for JUPITER 1.2.
It parses user-supplied or lawfully exported files only; no network access or
provider-specific assumptions. Exact input bytes are hashed before decoding.
"""
from __future__ import annotations
import csv, hashlib, io, json
from datetime import datetime
from typing import Any

def _aware_iso(value: str) -> str:
    if not isinstance(value, str) or not value: raise ValueError("ingested_at_utc_required")
    try: parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc: raise ValueError("invalid_ingested_at_utc") from exc
    if parsed.tzinfo is None: raise ValueError("timezone_required:ingested_at_utc")
    return parsed.isoformat()

def parse_local_payload(raw_payload: bytes, *, file_format: str, ingested_at_utc: str,
                         provider_label: str, resource: str, file_name: str,
                         records_path: str | None = None) -> dict[str, Any]:
    """Parse CSV/JSON/Parquet rows and create an immutable batch manifest.

    Parquet support is optional and requires pyarrow. All formats preserve the
    exact original bytes; parsing never normalizes provider fields.
    """
    if not isinstance(raw_payload, bytes): raise TypeError("raw_payload_must_be_bytes")
    if not raw_payload: raise ValueError("empty_payload_bytes")
    provider_label = str(provider_label).strip()
    resource = str(resource).strip()
    file_name = str(file_name).strip()
    if not provider_label or not resource or not file_name: raise ValueError("provider_resource_filename_required")
    fetched = _aware_iso(ingested_at_utc)
    fmt = file_format.lower().strip()
    decoded = None
    if fmt in {"csv", "json"}:
        try: decoded = raw_payload.decode("utf-8-sig")
        except UnicodeDecodeError as exc: raise ValueError("payload_must_be_utf8") from exc
    if fmt == "csv":
        reader = csv.DictReader(io.StringIO(decoded, newline=""))
        if not reader.fieldnames or any(not str(h or "").strip() for h in reader.fieldnames):
            raise ValueError("csv_headers_required")
        headers = [str(h).strip() for h in reader.fieldnames]
        if len(headers) != len(set(headers)): raise ValueError("duplicate_csv_headers")
        rows = []
        for index, row in enumerate(reader):
            if None in row: raise ValueError("csv_row_has_extra_columns:" + str(index))
            rows.append({str(k).strip(): v for k, v in row.items()})
    elif fmt == "parquet":
        try:
            import pyarrow.parquet as parquet
        except ImportError as exc:
            raise ValueError("parquet_support_requires_pyarrow") from exc
        try:
            table = parquet.read_table(io.BytesIO(raw_payload))
        except Exception as exc:
            raise ValueError("invalid_parquet_payload") from exc
        rows = table.to_pylist()
        parquet_columns = list(table.column_names)
        parquet_schema = str(table.schema)
    elif fmt == "json":
        try: parsed = json.loads(decoded)
        except json.JSONDecodeError as exc: raise ValueError("invalid_json_payload") from exc
        target = parsed
        if records_path:
            for part in records_path.split("."):
                if isinstance(target, dict) and part in target: target = target[part]
                elif isinstance(target, list) and part.isdigit() and int(part) < len(target): target = target[int(part)]
                else: raise ValueError("json_records_path_not_found")
        if not isinstance(target, list) or any(not isinstance(x, dict) for x in target):
            raise ValueError("json_records_must_be_array_of_objects")
        rows = target
    else:
        raise ValueError("unsupported_file_format")
    digest = hashlib.sha256(raw_payload).hexdigest()
    request_material = "|".join((provider_label, resource, file_name, digest))
    request_fingerprint = hashlib.sha256(request_material.encode()).hexdigest()
    batch_id = hashlib.sha256(("jupiter-local|" + request_material).encode()).hexdigest()[:32]
    manifest = {"batch_id": batch_id, "provider": provider_label, "resource": resource,
        "request_fingerprint": request_fingerprint, "fetched_at_utc": fetched,
        "raw_payload_sha256": digest, "record_count": len(rows),
        "schema_version": "jupiter-local-file-batch-1.2", "adapter_version": "explicit-mapping-required",
        "status": "FETCHED" if rows else "EMPTY", "source_file_name": file_name,
        "source_file_format": fmt}
    parse_audit = {"format": fmt, "record_count": len(rows), "raw_byte_count": len(raw_payload),
        "raw_payload_sha256": digest, "decoding": "BINARY" if fmt == "parquet" else "UTF8",
        "normalization_performed": False, "network_access_performed": False}
    if fmt == "parquet":
        parse_audit["columns"] = parquet_columns
        parse_audit["schema"] = parquet_schema
    return {"manifest": manifest, "raw_payload_bytes": raw_payload, "rows": rows,
        "parse_audit": parse_audit}
