output "vpc_id" {
  description = "Task Board VPC ID"
  value       = aws_vpc.main.id
}

output "vpc_cidr" {
  description = "Task Board VPC CIDR"
  value       = aws_vpc.main.cidr_block
}

output "public_subnet_id" {
  value = aws_subnet.public.id
}

output "worker_subnet_ids" {
  value = aws_subnet.workers[*].id
}

output "database_subnet_ids" {
  value = aws_subnet.database[*].id
}

output "eks_cluster_name" {
  value = aws_eks_cluster.main.name
}

output "eks_cluster_region" {
  value = var.aws_region
}

output "eks_node_group_name" {
  value = aws_eks_node_group.main.node_group_name
}

output "rds_endpoint" {
  description = "Private PostgreSQL endpoint, including port"
  value       = aws_db_instance.main.endpoint
}

output "rds_address" {
  description = "Private PostgreSQL hostname"
  value       = aws_db_instance.main.address
}

output "rds_database_name" {
  value = aws_db_instance.main.db_name
}

output "rds_username" {
  value = aws_db_instance.main.username
}

output "rds_password" {
  value     = random_password.db.result
  sensitive = true
}
