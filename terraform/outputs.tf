# outputs.tf: what Terraform prints after apply.
# Run terraform output to see these values again later.

output "app_image" {
  description = "The image the app container runs"
  value       = docker_image.app.name
}

output "app_url" {
  description = "Open this address in your browser"
  value       = "http://localhost:${var.app_port}/version"
}
