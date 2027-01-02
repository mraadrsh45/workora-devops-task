# variables.tf: the values you can change without editing main.tf.

variable "app_image" {
  description = "The notes app image on GitHub Container Registry, without the tag"
  type        = string
  default     = "ghcr.io/mraadrsh45/workora-devops-task"
}

variable "app_port" {
  description = "The port on your computer where the app is published"
  type        = number
  default     = 8081

  validation {
    condition     = var.app_port >= 1024 && var.app_port <= 65535
    error_message = "Choose a port from 1024 to 65535."
  }
}

variable "app_tag" {
  description = "The release of the app to run"
  type        = string
  default     = "v1.2.0"
}
