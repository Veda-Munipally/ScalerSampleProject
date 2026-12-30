resource "random_password" "db" {
  length           = 24
  special          = false
  override_special = ""
}

resource "aws_db_subnet_group" "main" {
  name       = "${var.project_name}-db-subnets"
  subnet_ids = aws_subnet.database[*].id

  tags = { Name = "${var.project_name}-db-subnets" }
}

resource "aws_security_group" "database" {
  name        = "${var.project_name}-rds-sg"
  description = "PostgreSQL accessible only from Task Board worker nodes"
  vpc_id      = aws_vpc.main.id

  tags = { Name = "${var.project_name}-rds-sg" }
}

resource "aws_vpc_security_group_ingress_rule" "database_from_workers" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.eks_workers.id
  from_port                    = 5432
  to_port                      = 5432
  ip_protocol                  = "tcp"
  description                  = "PostgreSQL from EKS worker security group"
}

resource "aws_vpc_security_group_egress_rule" "database_all" {
  security_group_id = aws_security_group.database.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

resource "aws_db_instance" "main" {
  identifier                 = "${var.project_name}-postgres"
  engine                     = "postgres"
  instance_class             = "db.t3.micro"
  allocated_storage          = 20
  max_allocated_storage      = 20
  storage_encrypted          = true
  db_name                    = "taskboard"
  username                   = "taskboardadmin"
  password                   = random_password.db.result
  port                       = 5432
  db_subnet_group_name       = aws_db_subnet_group.main.name
  vpc_security_group_ids     = [aws_security_group.database.id]
  publicly_accessible        = false
  multi_az                   = false
  backup_retention_period    = 0
  auto_minor_version_upgrade = true
  deletion_protection        = false
  skip_final_snapshot        = true
  apply_immediately          = true

  tags = { Project = var.project_name }
}
