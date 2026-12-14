resource "google_cloud_run_v2_service" "orchestrator_service" {
  name     = "${var.platform_prefix}-orchestrator"
  location = var.gcp_region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    vpc_access {
      network_interfaces {
        network = google_compute_network.platform_vpc.name
      }
      egress = "PRIVATE_RANGES_ONLY"
    }

    volumes {
      name = "cloudsql-socket"
      cloud_sql_instance {
        instances = [google_sql_database_instance.checkpoint_pg.connection_name]
      }
    }

    scaling {
      min_instance_count = 1
      max_instance_count = 10
    }

    containers {
      image = "${var.gcp_region}-docker.pkg.dev/${var.gcp_project}/${var.platform_prefix}-images/runtime-api:latest"

      volume_mounts {
        name       = "cloudsql-socket"
        mount_path = "/cloudsql"
      }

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
        name  = "AGENTIC_GCP_REGION"
        value = var.gcp_region
      }
      env {
        name  = "QDRANT_ENDPOINT_URL"
        value = var.qdrant_endpoint_url
      }
      env {
        name  = "QDRANT_ACCESS_TOKEN"
        value = var.qdrant_access_token
      }
      env {
        name  = "GROQ_PRIMARY_TOKEN"
        value = var.groq_primary_token
      }
      env {
        name  = "GATEWAY_API_TOKEN"
        value = var.gateway_api_token
      }
      env {
        name  = "PG_HOST"
        value = "/cloudsql/${google_sql_database_instance.checkpoint_pg.connection_name}"
      }
      env {
        name  = "PG_USERNAME"
        value = "platform_admin"
      }
      env {
        name  = "PG_PASSWORD"
        value = var.pg_password
      }
      env {
        name  = "PG_DATABASE"
        value = "agent_checkpoints"
      }
      env {
        name  = "EPHEMERAL_MEMORY_MODE"
        value = "false"
      }
      env {
        name  = "CACHE_REDIS_HOST"
        value = google_redis_instance.semantic_vector_cache.host
      }
      env {
        name  = "ENABLE_SEMANTIC_CACHE"
        value = "true"
      }
      env {
        name  = "LOGFIRE_WRITE_TOKEN"
        value = var.logfire_write_token
      }
    }
  }
}

resource "google_cloud_run_v2_service" "chat_console_service" {
  name     = "${var.platform_prefix}-console"
  location = var.gcp_region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    containers {
      image = "${var.gcp_region}-docker.pkg.dev/${var.gcp_project}/${var.platform_prefix}-images/chat-console:latest"

      env {
        name  = "ORCHESTRATOR_SERVICE_URL"
        value = google_cloud_run_v2_service.orchestrator_service.uri
      }
      env {
        name  = "LOGFIRE_WRITE_TOKEN"
        value = var.logfire_write_token
      }
    }
  }
}

resource "google_cloud_run_v2_service" "evalops_service" {
  name     = "${var.platform_prefix}-evalops"
  location = var.gcp_region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    containers {
      image = "${var.gcp_region}-docker.pkg.dev/${var.gcp_project}/${var.platform_prefix}-images/evalops-suite:latest"

      env {
        name  = "ORCHESTRATOR_SERVICE_URL"
        value = google_cloud_run_v2_service.orchestrator_service.uri
      }
      env {
        name  = "AGENTIC_GCP_PROJECT"
        value = var.gcp_project
      }
      env {
        name  = "GCS_ARCHIVE_BUCKET"
        value = google_storage_bucket.processed_documents.name
      }
      env {
        name  = "GROQ_PRIMARY_TOKEN"
        value = var.groq_primary_token
      }
    }
  }
}
