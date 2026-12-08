# Dependency Version Verification

Never guess or assume package versions. Always query the registry before writing version strings.

- Verify peer dependency compatibility before upgrading
- Use `yarn info <pkg> versions --json | jq '.[-5:]'` or equivalent to get recent versions
- In a Node project, keep the package manager it already uses; with none yet, use `yarn`
