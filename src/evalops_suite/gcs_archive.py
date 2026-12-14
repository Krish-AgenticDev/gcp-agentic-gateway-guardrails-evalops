"""Google Cloud Storage history store for persisting and listing EvalOps run reports."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import logfire
import pandas as pd


class GcsEvalHistoryStore:
    """Writes and reads JSON metric snapshots under `evalops-reports/` inside GCS."""

    REPORT_PREFIX = "evalops-reports/"

    def __init__(self, archive_bucket: str | None) -> None:
        self._bucket_name = archive_bucket

    @staticmethod
    def _storage_client() -> Any:
        from google.cloud import storage

        return storage.Client()

    def archive_run(self, frames: dict[str, pd.DataFrame], tag: str = "") -> str | None:
        """Upload evaluation DataFrames as JSON to GCS; returns `gs://...` URI or `None`."""
        if not self._bucket_name:
            logfire.warning("GCS archive bucket unset; skipping persistence.")
            return None

        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
        blob_key = f"{self.REPORT_PREFIX}{stamp}.json"
        report_doc = {
            "timestamp_utc": stamp,
            "run_label": tag or stamp,
            "mean_scores": {k: round(float(df[k].mean()), 3) for k, df in frames.items()},
            "sample_details": {k: df.to_dict(orient="records") for k, df in frames.items()},
        }

        try:
            gcs_object = self._storage_client().bucket(self._bucket_name).blob(blob_key)
            gcs_object.upload_from_string(json.dumps(report_doc, indent=2), content_type="application/json")
            return f"gs://{self._bucket_name}/{blob_key}"
        except Exception as exc:
            logfire.error(f"Failed archiving EvalOps snapshot: {exc}")
            return None

    def fetch_run_catalog(self) -> list[dict[str, Any]]:
        """List archived JSON reports sorted descending by UTC timestamp."""
        if not self._bucket_name:
            return []
        try:
            archive_ref = self._storage_client().bucket(self._bucket_name)
            catalog: list[dict[str, Any]] = []
            for gcs_item in archive_ref.list_blobs(prefix=self.REPORT_PREFIX):
                if Path(gcs_item.name).suffix != ".json":
                    continue
                parsed = json.loads(gcs_item.download_as_string())
                catalog.append(
                    {
                        "blob_path": gcs_item.name,
                        "timestamp_utc": parsed.get("timestamp_utc", gcs_item.name),
                        "run_label": parsed.get("run_label", gcs_item.name),
                        "mean_scores": parsed.get("mean_scores", {}),
                    }
                )
            return sorted(catalog, key=lambda rec: rec["timestamp_utc"], reverse=True)
        except Exception as exc:
            logfire.error(f"Failed listing GCS EvalOps reports: {exc}")
            return []
