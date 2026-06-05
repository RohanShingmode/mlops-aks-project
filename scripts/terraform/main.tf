# ============================================================
# Terraform — provision AKS cluster + ACR
# Run: terraform init && terraform plan && terraform apply
# ============================================================

terraform {
  required_version = ">= 1.6"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.100"
    }
  }
  # Store state in Azure Blob — NEVER local for team projects
  backend "azurerm" {
    resource_group_name  = "tfstate-rg"
    storage_account_name = "tfstatemlops"
    container_name       = "tfstate"
    key                  = "mlops-aks.tfstate"
  }
}

provider "azurerm" {
  features {}
}

# ---- Variables ----
variable "location" {
  default = "East US"
}

variable "resource_group_name" {
  default = "mlops-rg"
}

variable "aks_cluster_name" {
  default = "mlops-aks"
}

variable "acr_name" {
  description = "Must be globally unique"
  default     = "mlopsacrdemo"
}

variable "node_count" {
  default = 2
}

variable "node_vm_size" {
  # Standard_DS2_v2 = 2 CPU, 7GB RAM — good for ML inference (CPU)
  # Standard_NC6    = GPU node (use for training workloads)
  default = "Standard_DS2_v2"
}

# ---- Resource Group ----
resource "azurerm_resource_group" "mlops" {
  name     = var.resource_group_name
  location = var.location
}

# ---- Azure Container Registry ----
resource "azurerm_container_registry" "acr" {
  name                = var.acr_name
  resource_group_name = azurerm_resource_group.mlops.name
  location            = azurerm_resource_group.mlops.location
  sku                 = "Basic"
  admin_enabled       = false   # Use Managed Identity, not admin credentials
}

# ---- AKS Cluster ----
resource "azurerm_kubernetes_cluster" "aks" {
  name                = var.aks_cluster_name
  location            = azurerm_resource_group.mlops.location
  resource_group_name = azurerm_resource_group.mlops.name
  dns_prefix          = var.aks_cluster_name
  kubernetes_version  = "1.29"

  default_node_pool {
    name       = "system"
    node_count = var.node_count
    vm_size    = var.node_vm_size

    # Enable cluster autoscaler
    enable_auto_scaling = true
    min_count           = 1
    max_count           = 5
  }

  # System-assigned Managed Identity — no service principal needed
  # AKS uses this identity to pull from ACR, manage load balancers, etc.
  identity {
    type = "SystemAssigned"
  }

  # Enable monitoring with Azure Monitor (OMS agent)
  oms_agent {
    log_analytics_workspace_id = azurerm_log_analytics_workspace.aks.id
  }

  network_profile {
    network_plugin    = "azure"
    load_balancer_sku = "standard"
  }
}

# ---- Grant AKS permission to pull from ACR ----
# This is the Managed Identity pattern — no passwords stored anywhere
resource "azurerm_role_assignment" "aks_acr_pull" {
  principal_id                     = azurerm_kubernetes_cluster.aks.kubelet_identity[0].object_id
  role_definition_name             = "AcrPull"
  scope                            = azurerm_container_registry.acr.id
  skip_service_principal_aad_check = true
}

# ---- Log Analytics Workspace (Azure Monitor) ----
resource "azurerm_log_analytics_workspace" "aks" {
  name                = "mlops-logs"
  location            = azurerm_resource_group.mlops.location
  resource_group_name = azurerm_resource_group.mlops.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
}

# ---- Outputs ----
output "aks_name" {
  value = azurerm_kubernetes_cluster.aks.name
}

output "acr_login_server" {
  value = azurerm_container_registry.acr.login_server
}

output "get_credentials_command" {
  value = "az aks get-credentials --resource-group ${var.resource_group_name} --name ${var.aks_cluster_name}"
}
