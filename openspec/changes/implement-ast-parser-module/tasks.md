## 1. Module Contract

- [x] 1.1 Create `code_review_platform.modules.ast_parser` as an isolated backend module with no database, Flask request, or review pipeline dependency.
- [x] 1.2 Define typed parser result models for import symbols, file-defined functions, file-defined globals, known references, timing metadata, and parse failures.
- [x] 1.3 Add a small public service entry point that accepts Python source content for one file and returns the structured parser result.

## 2. Tree-Sitter Parsing

- [x] 2.1 Centralize Python tree-sitter parser creation using the existing `tree-sitter` and `tree-sitter-python` dependencies.
- [x] 2.2 Detect tree-sitter parse errors and return or raise an explicit parser failure that includes elapsed processing time.
- [x] 2.3 Traverse module-scope syntax nodes to extract direct imports, from-imports, aliases, source modules, and internal/external scope classification.
- [x] 2.4 Traverse module-scope syntax nodes to extract top-level function definitions while excluding nested functions and class methods.
- [x] 2.5 Traverse module-scope assignments to extract top-level globals, including destructured assignment targets, while excluding local assignments and imported symbols.
- [x] 2.6 Build symbol tables from imports, top-level functions, and top-level globals before extracting function-body references.
- [x] 2.7 Extract known references inside each top-level function body and classify each as `import`, `function`, or `global`.
- [x] 2.8 Filter parameters, local variables, builtins, unresolved names, and ambiguous symbols from the known references collection.
- [x] 2.9 Measure elapsed processing time for both successful parses and parse failures using monotonic timing.

## 3. Verification

- [x] 3.1 Add unit tests for parsing valid Python source and reporting invalid Python source.
- [x] 3.2 Add unit tests for direct imports, from-imports, aliases, relative imports, backend-package imports, and external import scope classification.
- [x] 3.3 Add unit tests for top-level functions, nested function exclusion, and class method exclusion.
- [x] 3.4 Add unit tests for simple global assignments, destructured global assignments, and function-local assignment exclusion.
- [x] 3.5 Add unit tests for imported-symbol references, same-file function references, same-file global references, and unknown-name filtering.
- [x] 3.6 Add a regression test proving variable reads are not classified as function calls.
- [x] 3.7 Run the backend test suite or the relevant parser-focused pytest subset and ensure all parser tests pass.
