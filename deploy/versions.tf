terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40"
    }
    archive = {
      source  = "hashicorp/archive"
      version = ">= 2.4"
    }
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.0"
    }
  }

  # Estado local por padrão. Para guardar no S3, veja backend.tf.example.
}

provider "aws" {
  region = var.region

  default_tags {
    tags = { Project = var.name }
  }
}

# Lê CLOUDFLARE_API_TOKEN do ambiente: um token com Zone > DNS > Edit só nesta zona.
provider "cloudflare" {}
