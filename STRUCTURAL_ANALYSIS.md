# Structural Analysis: enrollment_starter.py

## Design Issues Table

| **Issue** | **Functions Affected** | **Category** | **Why It Hurts Scalability** | **Why It Hurts Maintainability** |
|-----------|------------------------|-------------|------------------------------|--------------------------------|
| **Global constants used as business rules** | `get_student_enrollments`, `enroll_with_key`, `soft_unenroll_student`, `get_student_summary`, seed logic | Mixed (Config/Service/DB) | Hardcoded status values (enrolled/unenrolled) means status validation lives in multiple places. Adding a new status (e.g., "pending") requires changes across the codebase. No way to query for unknown status values. | Status strings are magic constants scattered throughout code. To change business rules (e.g., what "enrolled" means), you must search-and-replace across functions. No single source of truth for valid statuses. |
| **Database validation logic embedded in queries** | `get_student_enrollments`, `get_student_enrollment_history`, database layer functions | Database layer making service decisions | Query filtering by `status = ?` AND hardcoded STATUS_ENROLLED constant enforces enrollment rules at the persistence layer, not the service layer. If business rules change (e.g., include "pending" in active enrollments), the query must change. Cannot reuse queries with different business logic. | A developer reading `get_student_enrollments` must understand it filters by `STATUS_ENROLLED` — this business rule is not obvious from the function name alone. Query logic and business logic are tangled. |
| **Service logic mixed with data access in mutations** | `enroll_with_key`, `soft_unenroll_student` | Mixed (Service/DB) | `enroll_with_key` performs validation, calls service (`get_course_by_key`), then writes directly to database. Cannot reuse the validation logic or the write logic separately. Adding pre-enrollment checks (e.g., prerequisites, capacity limits) requires modifying the same function, causing it to grow unbounded. | `enroll_with_key` does 4 things: validate params, lookup course, insert/update enrollment, fetch result. Future developers cannot tell where the transaction boundary is or which step can fail independently. Testing requires mocking the entire function or the database. |
| **Orchestration logic buried in file export** | `export_database_snapshot` | Mixed (Service/Export/IO) | Export logic calls multiple service functions (`get_available_course_keys`, `get_all_enrollment_records`) to assemble a snapshot, then writes to file. If you need the same data in CSV, XML, or API format, you must duplicate this orchestration logic. If the snapshot structure changes, you modify an export function (not a data transformation layer). | A new developer cannot tell if `export_database_snapshot` is a report, a data dump, or a backup function. It mixes IO (file write) with business logic (knowing which data to collect) with service calls. To understand what data goes into the snapshot, you must trace through three service functions. |
| **No separation between read queries and filtering** | `get_student_enrollments`, `get_student_enrollment_history` | Database layer conflating query and business logic | Both functions query enrollments with joins, but one filters by status and one doesn't. If enrollment filtering rules change (e.g., filter by program, location, semester), you must refactor the query layer. Cannot parameterize the WHERE clause without risking SQL injection or code duplication. | Two nearly identical SELECT queries exist; changing one means manually checking if the other needs changes too. A developer cannot reuse query logic or understand why the two functions are different without reading all the SQL. |
| **Data transformation layer missing** | `rows_to_dicts`, all service functions returning dicts | Database + Service layers | All functions manually convert SQLite rows to dicts. If you need to add computed fields (e.g., days_enrolled, enrollment_percentage), you must modify each function. Cannot standardize data shape across layers. Clients call different functions and get inconsistent dict structures. | A developer adding a new field to the output must find all places where dicts are constructed and manually add the field. No type hints on dict structure. No single place to add defaults or transform field names (e.g., snake_case ↔ camelCase). |
| **Global state used across functions** | `CURRENT_STUDENT`, `AVAILABLE_COURSE_KEYS`, `SAMPLE_ENROLLMENTS`, `DB_PATH`, `SNAPSHOT_PATH` | Mixed (Config/State) | Hardcoded `CURRENT_STUDENT` means every call to enrollment functions is for one hardcoded user. Cannot run tests with different users without modifying globals. Cannot have multiple student contexts in one run. Scaling to multi-user requires refactoring all function signatures. | Any function that reads `CURRENT_STUDENT` has a hidden dependency. Tests must verify that the global wasn't modified. Adding a new configuration (e.g., semester, year) means updating the global dict and every function that uses it. No dependency injection pattern. |
| **No connection pooling or resource management** | `connect()` and all functions calling it | Database layer | Every function creates a new SQLite connection. For 100 concurrent API requests, this means 100 connection attempts. SQLite will serialize writes; performance degrades. No way to reuse connections or manage lifecycle. | Developers cannot tell if connection creation is expensive. If connection logic changes (e.g., adding timeout, retry logic), you must modify every function that calls `connect()`. The `with connect()` pattern is repeated 14+ times; any change to connection logic requires touching many functions. |
| **No validation abstraction** | `enroll_with_key`, `get_course_by_key`, `soft_unenroll_student` | Service layer | Validation is scattered: email format check in `enroll_with_key`, empty string check in `get_course_by_key`, ID check in `soft_unenroll_student`. Cannot reuse validation logic. Adding cross-field validation (e.g., "user must not be already enrolled") means modifying the function, not the validator. | A developer cannot tell which functions validate which fields. Errors are silently returned (e.g., `None` return for invalid key) with no error message or logging. If you need to validate user input in a different context (e.g., API endpoint), you must duplicate the validation. |
| **Aggregation logic mixed with service calls** | `get_student_summary`, `export_database_snapshot` | Service layer | `get_student_summary` calls `get_student_enrollment_history` then loops to count. This aggregation happens in Python, not the database. Cannot use database indexes or queries for performance. If you need to calculate statistics for 10,000 students, you fetch all their data into Python and loop — N+1 query risk. | It's unclear whether aggregation is a "service" responsibility or a reporting responsibility. If you need the same summary in a different format or with different aggregation rules, you must write a new function. No separation between data retrieval and business logic. |
| **Test setup and business logic in main()** | `main()` | Mixed (Test/Orchestration) | The `main()` function sets up the database, seeds data, runs a test flow, and prints results. Cannot run tests without running setup. Cannot test individual functions without the full main() context. Adding a new test means adding to main(); scaling tests requires refactoring main(). | A developer cannot run just the enrollment logic without running the print statements and full setup sequence. To understand what the code does, you read main() — but it's a test, not documentation. No pytest integration, no ability to parametrize tests. |
| **No error handling or logging** | All functions | All layers | Functions return `None` or `False` on failure with no context. If enrollment fails, the UI only sees `None` and cannot tell the user why (course not found? user already enrolled? database error?). Debugging production issues is impossible without adding print statements or catching exceptions at the call site. | A developer adding a feature (e.g., "show error to user") must add error handling to every function. Errors are not propagated consistently. A caller cannot distinguish between "not found" and "error" — both return `None`. |
| **Implicit schema coupling** | All database functions with hardcoded column names in SELECT, WHERE, INSERT | Database layer | Column names are hardcoded in 14+ SQL queries. If you rename a column (e.g., `course_id` → `course_key`), you must update every query. Schema and code are not versioned together. Migrations are manual and error-prone. | A developer modifying the database schema must find all SQL queries and manually update them. No query builder or ORM to catch mistakes at compile time. Adding a column means checking if all queries need to be updated. |
| **No clear layer boundaries** | All functions | All layers | Functions are procedural, not organized by layer. A caller cannot tell if they're calling a database function, a service function, or a top-level orchestrator. Mixing layers means you cannot swap out the database (SQLite → PostgreSQL) without rewriting multiple functions. Cannot unit test service logic without the database. | A new developer reading the file sees 20 functions with unclear responsibility. No module organization (DatabaseLayer, ServiceLayer, ExportLayer). Refactoring to add a repository pattern or dependency injection requires touching nearly every function. |

---

## Cross-Layer Dependency Issues

### Issue: Database Layer Decides on Business Rules

**Examples:**
- `get_student_enrollments` filters by `status = ?` and `STATUS_ENROLLED` — the enrollment status rule is enforced in the data layer, not the service layer.
- `seed_sample_data` uses `AVAILABLE_COURSE_KEYS` list but also reads from hardcoded `SAMPLE_ENROLLMENTS` — mixing static configuration with database seeding.

**Impact:** If the business rule changes (e.g., include "pending" enrollments in active list), the code must change at the data layer. Service layer has no way to express "get all enrollments with these statuses" — it must call different functions.

---

### Issue: Service Layer Exposes Implementation Details

**Examples:**
- `enroll_with_key` calls `get_course_by_key` (service function) and then queries the database directly — mixing abstraction levels within one function.
- `get_student_summary` calls `get_student_enrollment_history` then loops in Python — the caller can see that Python is used for aggregation, not the database.
- `export_database_snapshot` calls three separate service functions and assembles a dict — orchestration logic is hidden inside an export function.

**Impact:** Callers are tightly coupled to implementation choices. If `get_student_summary` switches from Python loops to a SQL aggregate, the return type might change. If orchestration logic is moved out of `export_database_snapshot`, callers relying on the old behavior break.

---

### Issue: Configuration and State Bleeding Into Layers

**Examples:**
- `CURRENT_STUDENT` is a global dict used in `main()` but not exposed to other functions — yet all enrollment functions assume a single hardcoded user.
- `DB_PATH` and `SNAPSHOT_PATH` are global constants — if you need to test with a different database or export path, you must patch globals.
- `AVAILABLE_COURSE_KEYS` is a list that mirrors database content — if the list changes, the database is not updated, or vice versa.

**Impact:** Tests cannot run in isolation. Multiple instances of the app cannot coexist. Configuration is not parameterized; to change it, you modify globals or the source code.

---

## Scalability Risks

1. **N+1 query pattern risk:** `get_student_summary` fetches all enrollments for one user to count them. If called for many users, this is O(n) queries. No way to batch queries or use SQL aggregates.

2. **No pagination:** `get_all_enrollment_records` returns all records at once. If the table grows to 100K+ records, this blows memory and is slow.

3. **No caching layer:** Every call to `get_available_course_keys` queries the database, even though course data rarely changes.

4. **Hardcoded user context:** All functions assume one user context (implicitly `CURRENT_STUDENT`). Multi-tenant or multi-session behavior is impossible without refactoring all signatures.

5. **File I/O in business logic:** `export_database_snapshot` does file I/O inside a function that should just prepare data. Cannot use the same function for API responses, logging, or caching.

---

## Maintainability Risks

1. **Magic constants:** Status strings, paths, and user data are scattered as globals. A developer cannot tell at a glance what `STATUS_ENROLLED` is or why it matters.

2. **Implicit type contracts:** Functions return `dict[str, Any]` with no schema documentation. A caller cannot tell if `"enrolled_at"` is a string, timestamp, or datetime object.

3. **Copy-paste SQL:** Many SELECT queries are similar but not identical (one filters by status, another doesn't). Bugs in one query might not be caught in the other.

4. **No error messages:** Functions return `None` or `False` on failure. A developer must read the source to understand why enrollment failed.

5. **Test-unfriendly:** Setup, logic, and verification are all in `main()`. Unit tests cannot test individual functions in isolation without mocking the entire module.

---

## Summary: Root Cause

The code is **procedural, not layered**. Functions perform multiple tasks (validation, data access, transformation, orchestration) without clear separation. No abstraction boundaries mean:

- **Business rules** live in query filters instead of service methods.
- **Configuration** bleeds into global state instead of being injected.
- **Orchestration** hides inside export functions instead of being explicit.
- **Data transformation** is repeated instead of centralized.
- **Testing and scaling** require modifying the core functions, not just using them differently.

**Next step for refactoring:** Create explicit layers (Data, Service, Export/Orchestration) with clear responsibilities, dependency injection for configuration, and service methods that express business intent instead of SQL details.
