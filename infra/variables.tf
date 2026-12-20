variable "region" {
  description = "AWS region"
  type        = string
  default     = "ap-south-1"
}

variable "instance_type" {
  description = "Server size. 2 GB of memory is the practical minimum for this stack."
  type        = string
  default     = "t3.small"
}

variable "allowed_cidrs" {
  description = "Addresses allowed to open the site, such as [\"203.0.113.7/32\"]. Keep this to your own address until HTTPS is set up."
  type        = list(string)
}

variable "github_repository" {
  description = "The repository allowed to deploy, as owner/name"
  type        = string
  validation {
    condition     = can(regex("^[^/*\\s]+/[^/*\\s]+$", var.github_repository))
    error_message = "Use the form owner/name."
  }
}

variable "github_subject" {
  description = "Set only if GitHub sends a different OIDC subject from repo:OWNER/NAME:environment:production"
  type        = string
  default     = null
}
