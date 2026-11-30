# Validating Terraform

Validate Terraform with `~/.local/share/llm/bin/tf-validate <dir>`, one plain command that changes
no file in the repo. A repo's own validate path also serves when it leaves tracked files alone.

A validate or plan must leave every tracked file as it was. A plain `terraform init` can rewrite
the committed `.terraform.lock.hcl`, and the `.terraform` directory it leaves can stop matching the
lockfile. For a plan, init the way tf-validate does, with `-lockfile=readonly` and a `TF_DATA_DIR`
made for the run, or report that you couldn't plan without changing tracked files.
