# Validating Terraform

Validate Terraform with `~/.local/share/llm/bin/tf-validate <dir>`, one plain command that changes
no file in the repo. A repo's own validate path also serves when it leaves tracked files alone.

A validate or plan must leave every tracked file as it was. A plain `terraform init` can rewrite
the committed `.terraform.lock.hcl`, and the `.terraform` directory it leaves can stop matching the
lockfile. For a plan, run the init and the plan with one `TF_DATA_DIR` made for the run. Init with
`-lockfile=readonly` where the directory has a `.terraform.lock.hcl`. When the init or the plan
fails on that lockfile, such as on a checksum or a provider it lacks, stop. Report that you
couldn't plan without changing tracked files. When the task needs the lockfile to change, such as
adding a provider, report that and ask the user to run the init. Accepting checksums that lockfile
lacks, in place or in a copy, is the user's call.
