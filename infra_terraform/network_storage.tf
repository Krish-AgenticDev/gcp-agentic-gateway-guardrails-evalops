locals {
  enabled_gcp_services = toset([
    "run.googleapis.com",
    "sqladmin.googleapis.com",
    "artifactregistry.googleapis.com",
    "aiplatform.googleapis.com",
    "pubsub.googleapis.com",
    "eventarc.googleapis.com",
    "redis.googleapis.com",
    "vpcaccess.googleapis.com",
    "compute.googleapis.com",
    "documentai.googleapis.com",
  ])
}

resource "google_project_service" "core_apis" {
  for_each           = local.enabled_gcp_services
  service            = each.key
  disable_on_destroy = false
}

data "google_project" "current_project" {
  project_id = var.gcp_project
}

resource "google_compute_network" "platform_vpc" {
  name                    = "${var.platform_prefix}-vpc"
  auto_create_subnetworks = true
  depends_on              = [google_project_service.core_apis]
}

resource "google_redis_instance" "semantic_vector_cache" {
  name               = "${var.platform_prefix}-redis"
  tier               = "BASIC"
  memory_size_gb     = 1
  location_id        = "${var.gcp_region}-a"
  authorized_network = google_compute_network.platform_vpc.id
  redis_version      = "REDIS_7_0"
  display_name       = "Agentic Semantic Vector Cache"

  depends_on = [google_project_service.core_apis]
}

resource "google_storage_bucket" "landing_documents" {
  name                        = "${var.gcp_project}-${var.platform_prefix}-landing"
  location                    = var.gcp_region
  uniform_bucket_level_access = true
  force_destroy               = true
}

resource "google_storage_bucket" "processed_documents" {
  name                        = "${var.gcp_project}-${var.platform_prefix}-archive"
  location                    = var.gcp_region
  uniform_bucket_level_access = true
  force_destroy               = true
}

resource "google_artifact_registry_repository" "image_registry" {
  location      = var.gcp_region
  repository_id = "${var.platform_prefix}-images"
  description   = "Container registry for Agentic RAG orchestrator, worker, console, and evalops."
  format        = "DOCKER"

  depends_on = [google_project_service.core_apis]
}
