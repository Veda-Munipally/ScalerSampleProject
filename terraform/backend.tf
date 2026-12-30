terraform {
  backend "s3" {
    bucket       = "task-board-tfstate-263011180922-ap-south-1-20261229"
    key          = "task-board/terraform.tfstate"
    region       = "ap-south-1"
    encrypt      = true
    use_lockfile = true
  }
}
