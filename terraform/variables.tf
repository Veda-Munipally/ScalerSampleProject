variable "aws_region" {
  description = "AWS region for DevOps Task Board"
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "task-board"
}

variable "vpc_cidr" {
  description = "CIDR block for the dedicated project VPC"
  type        = string
  default     = "10.1.0.0/16"
}
