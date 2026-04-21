## ADDED Requirements

### Requirement: Parse a single Python file
The system SHALL provide an independent backend parser capability that accepts one Python file's source content and returns a structured parse result without requiring database access, REST request context, or review pipeline execution.

#### Scenario: Parse valid Python source
- **WHEN** the parser receives syntactically valid Python source for one file
- **THEN** the parser returns a structured result containing imports, functions, globals, references, and timing metadata

#### Scenario: Reject invalid Python source
- **WHEN** the parser receives Python source that tree-sitter marks as containing syntax errors
- **THEN** the parser reports the parse failure explicitly instead of returning partially trusted symbol data

### Requirement: Extract import symbols
The system SHALL extract each import-bound symbol from top-level Python import statements with the symbol name, source module, and scope classification.

#### Scenario: Extract direct imports
- **WHEN** the source contains `import requests`
- **THEN** the parser records an import symbol named `requests` with source module `requests`

#### Scenario: Extract aliased imports
- **WHEN** the source contains `import requests as http` or `from pathlib import Path as FilePath`
- **THEN** the parser records the alias as the usable symbol name and preserves the original source module information

#### Scenario: Classify internal imports
- **WHEN** the source contains a relative import or an import from the backend project package
- **THEN** the parser classifies the import scope as repository-internal

#### Scenario: Classify external imports
- **WHEN** the source imports a module outside the backend project package with no relative import marker
- **THEN** the parser classifies the import scope as external

### Requirement: Extract top-level functions
The system SHALL extract Python functions defined at file module scope and distinguish them from nested functions, methods, and imported callable symbols.

#### Scenario: Extract module-level function
- **WHEN** the source contains `def analyze(content):` at module scope
- **THEN** the parser records `analyze` as a file-defined function

#### Scenario: Ignore nested function definitions
- **WHEN** the source contains a function definition nested inside another function
- **THEN** the parser does not record the nested definition as a top-level file-defined function

#### Scenario: Ignore class methods
- **WHEN** the source contains a method definition inside a class
- **THEN** the parser does not record the method as a top-level file-defined function

### Requirement: Extract top-level globals
The system SHALL extract module-scope global variable names introduced by assignments while excluding function-local variables and imported symbols.

#### Scenario: Extract simple global assignment
- **WHEN** the source contains `DEFAULT_TIMEOUT = 30` at module scope
- **THEN** the parser records `DEFAULT_TIMEOUT` as a file-defined global variable

#### Scenario: Extract destructured global assignment
- **WHEN** the source contains `HOST, PORT = load_config()` at module scope
- **THEN** the parser records both `HOST` and `PORT` as file-defined global variables

#### Scenario: Ignore function-local assignment
- **WHEN** the source contains `result = call()` inside a function body
- **THEN** the parser does not record `result` as a file-defined global variable

### Requirement: Extract known function references
The system SHALL extract references made inside each top-level function body only when the referenced symbol resolves to an extracted import symbol, same-file top-level function, or same-file global variable.

#### Scenario: Reference imported symbol
- **WHEN** a top-level function calls or reads a symbol imported by the file
- **THEN** the parser records a reference for that function with source type `import` and the referenced import symbol

#### Scenario: Reference same-file function
- **WHEN** a top-level function calls another top-level function defined in the same file
- **THEN** the parser records a reference for that function with source type `function` and the referenced function name

#### Scenario: Reference same-file global
- **WHEN** a top-level function reads a module-scope global variable
- **THEN** the parser records a reference for that function with source type `global` and the referenced global name

#### Scenario: Filter unknown names
- **WHEN** a top-level function references a local variable, parameter, builtin, or otherwise unresolved name
- **THEN** the parser excludes that name from the known references collection

#### Scenario: Do not confuse variables and calls
- **WHEN** a top-level function reads a global variable and calls a same-file function in the same body
- **THEN** the parser records each reference with the correct source type and does not classify a variable read as a function call

### Requirement: Include timing metadata
The system SHALL measure and return elapsed processing time for every parse operation.

#### Scenario: Timing included on success
- **WHEN** the parser successfully parses a Python file
- **THEN** the result includes elapsed processing time in milliseconds

#### Scenario: Timing included on parse failure
- **WHEN** the parser detects a parse failure
- **THEN** the failure report includes elapsed processing time in milliseconds
