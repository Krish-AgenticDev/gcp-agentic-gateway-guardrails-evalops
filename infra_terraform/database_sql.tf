resource "google_sql_database_instance" "checkpoint_pg" {
  name                = "${var.platform_prefix}-pg"
  database_version    = "POSTGRES_15"
  region              = var.gcp_region
  deletion_protection = false

  settings {
    tier = "db-f1-micro"

    ip_configuration {
      ipv4_enabled = true
    }
  }
}

resource "google_sql_database" "checkpoint_schema" {
  name     = "agent_checkpoints"
  instance = google_sql_database_instance.checkpoint_pg.name
}

resource "google_sql_user" "platform_admin" {
  name     = "platform_admin"
  instance = google_sql_database_instance.checkpoint_pg.name
  password = var.pg_password
}
