variable "gcp_project" {
  description = "Google Cloud Project hosting the Agentic Gateway, Guardrails, and EvalOps platform."
  type        = string
}

variable "gcp_region" {
  description = "Target GCP deployment region."
  type        = string
  default     = "us-central1"
}

variable "platform_prefix" {
  description = "Unique resource naming prefix across Cloud Run, Storage, SQL, and Registry."
  type        = string
  default     = "agentic-evalops"
}

variable "docai_processor_id" {
  description = "Document AI processor identifier used for PDF extraction."
  type        = string
}

variable "qdrant_endpoint_url" {
  description = "Qdrant Cloud cluster HTTPS endpoint."
  type        = string
}

variable "qdrant_access_token" {
  description = "Qdrant API access token."
  type        = string
  sensitive   = true
}

variable "groq_primary_token" {
  description = "Primary Groq inference credential."
  type        = string
  sensitive   = true
}

variable "gateway_api_token" {
  description = "Portkey AI Gateway token."
  type        = string
  sensitive   = true
}

variable "pg_password" {
  description = "Cloud SQL Postgres user password for agent checkpoint persistence."
  type        = string
  sensitive   = true
}

variable "logfire_write_token" {
  description = "Pydantic Logfire ingestion token."
  type        = string
  default     = ""
  sensitive   = true
}
