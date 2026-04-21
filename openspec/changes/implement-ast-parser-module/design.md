## Context

The backend already contains a modular Flask codebase under `code_review_platform.modules` and includes `tree-sitter` plus `tree-sitter-python` dependencies. The current review pipeline is diff-oriented, so it cannot reliably answer questions that require same-file context such as whether a referenced symbol is imported, globally defined, or defined as another function in the same file.

This change is an exploration milestone, not a pipeline integration milestone. The parser should be implemented as an independent backend module with a small public service API that can be tested directly without adding REST controllers, database models, migrations, or changes to existing review execution.

## Goals / Non-Goals

**Goals:**

- Provide a standalone Python single-file parser module that follows the backend single-responsibility and module-isolation expectations.
- Return structured data for import symbols, top-level functions, top-level globals, function-level known references, and timing metadata.
- Use `tree-sitter-python` for syntax parsing so the implementation can inspect syntax node types instead of relying on regular expressions.
- Keep parsing deterministic and testable with representative unit tests.
- Avoid database access and migrations because parsing is an in-memory operation.

**Non-Goals:**

- Do not integrate the parser into the AI review pipeline in this change.
- Do not parse multi-file repository relationships, type information, dynamic imports, runtime alias resolution beyond syntax-visible aliases, or project-specific business rules.
- Do not expose a new REST endpoint unless later implementation discovers a strong need; direct service tests are sufficient for this proposal.
- Do not support languages other than Python in this capability.

## Decisions

1. Implement a new independent module under `code_review_platform.modules.ast_parser`.

   Rationale: This keeps AST parsing separate from `review_system` so the exploration can evolve without changing review behavior. It also matches the existing backend module layout and the architecture rule that each component should have a clear responsibility.

   Alternative considered: Add helper functions directly to `review_system`. This was rejected because it couples an exploratory parser to the production review pipeline too early.

2. Model parser output with typed dataclasses or equivalent immutable-friendly value objects.

   Rationale: The parser needs to return structured imports, functions, globals, references, and timing metadata. Explicit output types make the contract testable and reduce ambiguity around whether a symbol is an import, function, or global.

   Alternative considered: Return nested dictionaries only. This is simpler initially but makes correctness regressions harder to catch and weakens the module contract.

3. Build symbol tables before classifying references.

   Rationale: Correctly filtering unknown references requires known import aliases, same-file function names, and same-file global names. A symbol-table pass followed by function-body reference extraction is clearer and safer than trying to classify everything opportunistically during traversal.

   Alternative considered: Strict single-pass parsing. This may be possible, but a two-phase traversal over one tree is still linear in file size and better supports correctness in the exploration phase.

4. Classify only syntax-visible known references.

   Rationale: The requirement explicitly filters unknown sources and focuses on imports, same-file functions, and same-file globals. The parser should not infer unresolved runtime state or project-specific semantics.

   Alternative considered: Include all identifiers and let consumers filter. This was rejected because it moves the ambiguity downstream and recreates the false-positive risk this change is meant to reduce.

5. Use built-in monotonic timing around each parse operation.

   Rationale: The parser must report timing for every processing run. A simple elapsed milliseconds field from `time.perf_counter()` is sufficient and avoids external observability dependencies.

   Alternative considered: Add framework-level metrics. This is unnecessary while the parser is not integrated into runtime services.

## Risks / Trade-offs

- [Risk] Tree-sitter node shapes may differ across dependency versions. -> Mitigation: centralize parser creation and node helpers, and cover import/function/global/reference cases with unit tests.
- [Risk] Python syntax edge cases can lead to false classifications. -> Mitigation: start with explicit supported constructs, skip unresolved or ambiguous identifiers, and add tests for aliases, attribute calls, nested scopes, and local assignments.
- [Risk] A two-phase traversal is not a literal one-pass stream. -> Mitigation: keep traversal linear in file size, avoid repository-wide state, and document that the parser performs bounded in-memory analysis of one file.
- [Risk] Import scope classification may be imperfect without full dependency metadata. -> Mitigation: classify repository-internal imports by known project package prefixes and relative imports, and classify remaining imports as third-party/standard external scope unless a later dependency map is added.
- [Risk] Parser errors could leak into downstream consumers. -> Mitigation: return explicit parse error status or raise a domain-specific parser error for invalid Python so callers can handle failures deliberately.
