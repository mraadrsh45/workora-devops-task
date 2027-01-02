# main.tf: the notes app and Redis on your computer, described as code.

terraform {
  required_version = ">= 1.6"

  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 4.7"
    }
  }
}

# The Docker provider finds Docker by itself: Docker Desktop on Windows, the
# Docker socket on Linux and macOS. So this block can stay empty.
provider "docker" {}

resource "docker_network" "notes" {
  name = "notes-tf"
}

resource "docker_image" "redis" {
  name         = "redis:8-alpine"
  keep_locally = true
}

resource "docker_image" "app" {
  name         = "${var.app_image}:${var.app_tag}"
  keep_locally = true
}

resource "docker_container" "redis" {
  name    = "notes-redis-tf"
  image   = docker_image.redis.image_id
  command = ["redis-server", "--save", "60", "1", "--loglevel", "warning"]

  networks_advanced {
    name = docker_network.notes.id
  }
}

resource "docker_container" "app" {
  name  = "notes-app-tf"
  image = docker_image.app.image_id
  init  = true

  env = ["REDIS_URL=redis://${docker_container.redis.name}:6379/0"]

  ports {
    internal = 8000
    external = var.app_port
  }

  networks_advanced {
    name = docker_network.notes.id
  }
}
