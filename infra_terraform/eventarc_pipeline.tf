resource "google_service_account" "ingestion_worker_identity" {
  account_id   = "${var.platform_prefix}-ingest"
  display_name = "Eventarc Knowledge Ingestion Worker Identity"
}

resource "google_project_iam_member" "worker_permissions" {
  for_each = toset([
    "roles/storage.objectAdmin",
    "roles/logging.logWriter",
    "roles/aiplatform.user",
    "roles/eventarc.eventReceiver",
    "roles/run.invoker",
    "roles/documentai.apiUser",
  ])
  project = var.gcp_project
  role    = each.key
  member  = "serviceAccount:${google_service_account.ingestion_worker_identity.email}"
}

data "google_storage_project_service_account" "gcs_broker" {
  project = var.gcp_project
}

resource "google_project_iam_member" "gcs_event_publisher" {
  project = var.gcp_project
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${data.google_storage_project_service_account.gcs_broker.email_address}"
}

resource "time_sleep" "eventarc_agent_propagation" {
  create_duration = "30s"
  depends_on      = [google_project_service.core_apis]
}

resource "google_project_iam_member" "eventarc_agent_grant" {
  project    = var.gcp_project
  role       = "roles/eventarc.serviceAgent"
  member     = "serviceAccount:service-${data.google_project.current_project.number}@gcp-sa-eventarc.iam.gserviceaccount.com"
  depends_on = [time_sleep.eventarc_agent_propagation]
}

resource "google_cloud_run_v2_service" "ingestion_worker_service" {
  name     = "${var.platform_prefix}-ingestion"
  location = var.gcp_region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_ONLY"

  template {
    service_account = google_service_account.ingestion_worker_identity.email

    containers {
      image = "${var.gcp_region}-docker.pkg.dev/${var.gcp_project}/${var.platform_prefix}-images/ingestion-worker:latest"

      resources {
        limits = {
          cpu    = "1"
          memory = "2Gi"
        }
      }

      env {
        name  = "AGENTIC_GCP_PROJECT"
        value = var.gcp_project
      }
      env {
        name  = "GCS_LANDING_BUCKET"
        value = google_storage_bucket.landing_documents.name
      }
      env {
        name  = "GCS_ARCHIVE_BUCKET"
        value = google_storage_bucket.processed_documents.name
      }
      env {
        name  = "DOCAI_PROCESSOR_ID"
        value = var.docai_processor_id
      }
      env {
        name  = "QDRANT_ENDPOINT_URL"
        value = var.qdrant_endpoint_url
      }
      env {
        name  = "QDRANT_ACCESS_TOKEN"
        value = var.qdrant_access_token
      }
    }
  }
}

resource "google_eventarc_trigger" "landing_bucket_trigger" {
  name     = "${var.platform_prefix}-landing-trigger"
  location = var.gcp_region

  matching_criteria {
    attribute = "type"
    value     = "google.cloud.storage.object.v1.finalized"
  }

  matching_criteria {
    attribute = "bucket"
    value     = google_storage_bucket.landing_documents.name
  }

  destination {
    cloud_run_service {
      service = google_cloud_run_v2_service.ingestion_worker_service.name
      region  = var.gcp_region
      path    = "/v1/events/ingest"
    }
  }

  service_account = google_service_account.ingestion_worker_identity.email

  depends_on = [
    google_project_iam_member.worker_permissions,
    google_project_iam_member.gcs_event_publisher,
    google_project_iam_member.eventarc_agent_grant,
  ]
}
