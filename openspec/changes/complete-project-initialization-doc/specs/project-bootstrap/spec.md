## ADDED Requirements

### Requirement: Backend bootstrap baseline
The system MUST provide a backend bootstrap baseline using Python3, Flask, LangChain, and uv, including reproducible dependency installation and startup commands.

#### Scenario: Backend can be initialized reproducibly
- **WHEN** a developer follows the documented backend bootstrap steps on a clean machine
- **THEN** dependencies are installed successfully and the Flask service starts without requiring undocumented manual steps

### Requirement: Frontend bootstrap baseline
The system MUST provide a frontend bootstrap baseline using Vue3 and Vite, including reproducible dependency installation and startup commands.

#### Scenario: Frontend can run in development mode
- **WHEN** a developer follows the documented frontend bootstrap steps
- **THEN** the frontend dev server starts successfully and serves the initial application page

### Requirement: Frontend-backend connectivity verification
The system SHALL provide a minimal integration path for the frontend to call a backend endpoint and display the returned status.

#### Scenario: Frontend receives backend health response
- **WHEN** the frontend invokes the designated backend health endpoint in local development
- **THEN** the frontend receives a successful response and renders a clear connectivity status

### Requirement: Backend-database connectivity verification
The system SHALL verify database reachability through a lightweight connectivity check that does not depend on business-domain tables.

#### Scenario: Backend reports database connectivity status
- **WHEN** the backend executes its database connectivity probe
- **THEN** the service reports whether the database is reachable with a machine-readable status in the health response

### Requirement: Local configuration baseline
The system MUST define a local configuration baseline using committed example configuration files and environment-variable overrides for sensitive values.

#### Scenario: Local config is prepared from example
- **WHEN** a developer creates local config from the documented example file
- **THEN** the application starts using local defaults while allowing sensitive values to be provided via environment variables
