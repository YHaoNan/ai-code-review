## ADDED Requirements

### Requirement: Configuration management module entry
The system SHALL provide a configuration management module under global settings, and it MUST expose four tabs: issue categories, severity levels, rules management, and other configuration.

#### Scenario: User opens configuration management page
- **WHEN** user navigates to the global configuration module
- **THEN** user sees a tabbed page containing issue categories, severity levels, rules management, and other configuration sections

### Requirement: Issue category CRUD with prompt constraints
The system MUST support create, read, update, and delete for issue categories with fields `name`, `prompt`, and `color`, and the `prompt` length MUST NOT exceed 2000 characters.

#### Scenario: Create issue category with valid prompt
- **WHEN** user submits a new issue category with a prompt length less than or equal to 2000 characters
- **THEN** system persists the category and displays it in card view

#### Scenario: Reject issue category prompt overflow
- **WHEN** user submits an issue category with a prompt length greater than 2000 characters
- **THEN** system rejects the request with validation error and does not persist data

### Requirement: Severity level CRUD with prompt constraints
The system MUST support create, read, update, and delete for severity levels with fields `name`, `prompt`, and `color`, and the `prompt` length MUST NOT exceed 2000 characters.

#### Scenario: Update severity level with valid data
- **WHEN** user updates an existing severity level with valid name, prompt, and color
- **THEN** system persists the update and card list reflects latest values

#### Scenario: Reject severity prompt overflow
- **WHEN** user submits a severity level prompt longer than 2000 characters
- **THEN** system rejects the request and returns a validation error response

### Requirement: Rules CRUD and constraints
The system MUST support create, read, update, and delete for rules with fields `name`, `summary`, `exclude_file_patterns`, `content`, and `tags`; rule content MUST NOT exceed 2000 characters; and rules with existing references MUST NOT be deletable.

#### Scenario: Create rule with tags and optional exclude patterns
- **WHEN** user creates a rule with valid fields and tag selections
- **THEN** system persists the rule, creates missing tags, and returns the normalized rule payload

#### Scenario: Reject deletion for referenced rule
- **WHEN** user attempts to delete a rule whose reference count is greater than zero
- **THEN** system rejects deletion and returns an explicit “referenced rule cannot be deleted” error

### Requirement: Rules search and usage visibility
The system SHALL support rules search by `name`, `summary`, and `tags`, and it SHALL return each rule's reference count in list responses.

#### Scenario: Search rules by tag keyword
- **WHEN** user searches rules with a tag filter keyword
- **THEN** system returns only matching rules and each result includes current reference count

### Requirement: Other configuration management
The system MUST support managing additional key-value style configurations, and it MUST include `ignorefiles` as a managed item in MVP.

#### Scenario: Update ignorefiles configuration
- **WHEN** user updates the `ignorefiles` value in the other configuration tab
- **THEN** system persists the value and returns updated configuration on subsequent reads

### Requirement: Backend architecture compliance for configuration domain
The system MUST implement configuration APIs using MVC layering where controllers expose JSON APIs, services enforce business rules, and models use Flask-SQLAlchemy for data persistence.

#### Scenario: Delete rule request follows layered processing
- **WHEN** controller receives a delete rule request
- **THEN** controller delegates business validation to service and service reads model state before returning final decision
