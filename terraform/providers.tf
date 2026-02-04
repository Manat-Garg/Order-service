terraform {
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.20"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.9"
    }
  }
}

# provider "kubernetes" {
#   config_path = var.kubeconfig
# }

# provider "helm" {
#   config_path    = var.kubeconfig
#   load_config_file = false
# }


provider "kubernetes" {
  config_path    = pathexpand("~/.kube/config")
  config_context = "rancher-desktop"
}

provider "helm" {
  kubernetes {
    config_path    = pathexpand("~/.kube/config")
    config_context = "rancher-desktop"
  }
}