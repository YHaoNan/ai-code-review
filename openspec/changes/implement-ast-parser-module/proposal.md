## Why

The current review MVP relies mainly on unified diff content, which lacks the surrounding code knowledge needed to distinguish real issues from missing-context false positives. A focused Python single-file AST parser gives the backend a reliable first step toward extracting imports, definitions, globals, and local references before broader code review pipeline integration.

## What Changes

- Add an independent backend AST parsing module focused on Python single-file parsing.
- Extract import symbols with name, source module, and scope classification.
- Extract top-level function definitions and global variables from a Python file.
- Extract function-level references to known imports, same-file functions, and same-file globals while filtering unresolved names.
- Include built-in timing for each parse operation.
- Keep the module isolated from the current review pipeline and avoid API or database changes in this exploration phase.

## Capabilities

### New Capabilities

- `python-ast-parser`: Parse a single Python file and return structured imports, functions, globals, known function references, and timing metadata.

### Modified Capabilities

- None.

## Impact

- Affected code: backend Python source under `backend/src/code_review_platform/modules/`, most likely as a new standalone module.
- Affected tests: backend unit tests covering Python import parsing, function/global extraction, reference classification, unresolved-name filtering, and timing metadata.
- Dependencies: existing `tree-sitter` and `tree-sitter-python` dependencies are expected to be reused; no new database dependency or Flask-Migrate migration is required.
- APIs/systems: no public REST API, database schema, or existing code review pipeline behavior changes are required for this proposal.
