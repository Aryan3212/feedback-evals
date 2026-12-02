terraform {
  required_version = ">= 1.14.0, < 2.0.0"

  backend "s3" {
    key          = "feedback-evals/production.tfstate"
    region       = "ap-south-1"
    encrypt      = true
    use_lockfile = true
  }
}
