output "orchestrator_endpoint" {
  description = "Public HTTPS URI for the FastAPI Agentic RAG Orchestrator."
  value       = google_cloud_run_v2_service.orchestrator_service.uri
}

output "chat_console_endpoint" {
  description = "Public HTTPS URI for the Streamlit interactive user console."
  value       = google_cloud_run_v2_service.chat_console_service.uri
}

output "evalops_workbench_endpoint" {
  description = "Public HTTPS URI for the continuous RAGAS & Guardrail EvalOps suite."
  value       = google_cloud_run_v2_service.evalops_service.uri
}

output "landing_gcs_bucket" {
  description = "GCS bucket watched by Eventarc for automatic document ingestion."
  value       = google_storage_bucket.landing_documents.name
}

output "archive_gcs_bucket" {
  description = "GCS bucket archiving processed JSON chunks and EvalOps reports."
  value       = google_storage_bucket.processed_documents.name
}
