# AGENTS.md — Django Engineering Guidelines

## 1. Mission and priorities
Build maintainable, secure, idiomatic Django applications. These rules are inspired by Two Scoops of Django and the Zen of Python, supplemented by modern Django engineering practices. They are not a verbatim reproduction of the book.

Prioritize correctness, security, readability, maintainability, then performance. Prefer boring, proven solutions. Follow existing repository conventions unless they conflict with security or correctness. Use the installed Django version's supported APIs; do not assume a particular version.

## 2. Agent workflow
- Before editing, inspect README, dependency manifests, settings, existing apps, tests, and nearby code. Check git status without discarding user changes.
- Identify the smallest coherent change. For nontrivial work, state a short plan and affected modules.
- Reuse existing functionality before adding abstractions or dependencies.
- Do not silently change public APIs, database contracts, authentication, or deployment architecture.
- Never delete user data, reset databases, run destructive migrations, or expose secrets without authorization.
- Add or update tests and documentation with behavior changes.
- Report changed files, design decisions, test results, and unresolved risks. Never claim tests passed unless executed successfully.

## 3. Architecture
Prefer a modular monolith. Organize apps by business capability, not technical layer. Keep the project package for configuration and root routing. Avoid circular app dependencies and generic dumping-ground apps.

Illustrative layout (adapt to the existing repository; do not create empty layers):

```text
project/
  manage.py
  config/
    settings/
      base.py
      local.py
      production.py
      test.py
    urls.py
    asgi.py
    wsgi.py
  apps/
    accounts/
    materials/
    quizzes/
    practice/
  templates/
  static/
  staticfiles/  # generated; ignored by Git
  media/        # local uploads; ignored by Git
  AGENTS.md
```

All project-owned templates and static assets MUST live in the centralized project-level directories defined below. App-local presentation directories are forbidden for internal applications. Third-party and independently distributable packages are exempt. Keep tests near their owning app. Prefer explicit imports, clear names, PEP 8, and the repository's formatter/linter.

## 4. Business logic boundaries
- Views orchestrate HTTP requests, permissions, validation, and responses; keep them thin.
- Models own entity behavior and local invariants. Use model methods for behavior naturally belonging to an entity.
- Managers and QuerySets encapsulate reusable database queries.
- Forms and serializers validate boundary input. Do not put unrelated workflows in them.
- Introduce services for complex multi-model workflows, external integrations, or explicit transaction boundaries. Do not require a service for every CRUD operation.
- Introduce dedicated query modules only when query complexity warrants them.
- Prefer explicit function calls over signals for core business workflows. Use signals sparingly for genuinely decoupled side effects.
- Keep templates presentation-oriented. Do not put database access or business rules in templates.
- Avoid generic repositories wrapping Django ORM, unnecessary interfaces, deep inheritance, and speculative abstractions.

## 5. Models and database
- Prefer Django ORM and migrations. Use raw SQL only with a documented need and parameterized queries.
- Define clear field names, appropriate types, explicit relationship deletion behavior, and meaningful constraints.
- Use database constraints for enforceable invariants and uniqueness. Do not rely solely on application validation under concurrency.
- Distinguish blank from null; normally avoid null on string fields unless semantics require it.
- Use timezone-aware datetimes and Decimal for money. Use TextChoices for stable enumerations where appropriate.
- Do not assume save() calls full_clean(); validate at appropriate boundaries.
- Use select_related/prefetch_related to prevent demonstrated N+1 queries. Add indexes based on query patterns, not speculation.
- Use transaction.atomic() for multi-write invariants; keep transactions short. Do not perform slow network calls inside them. Use on_commit for post-commit task dispatch when appropriate.
- Never modify already deployed migrations casually. Create new migrations; review schema and data migration risks. Use historical models in data migrations.
- If starting a new project, consider a custom user model before the first migration. Do not swap an existing user model casually. Reference settings.AUTH_USER_MODEL or get_user_model() appropriately.

## 6. Views, URLs, forms, and APIs
- Choose function-based or class-based views based on clarity. Prefer built-in generic views for straightforward CRUD where they fit.
- Use named, namespaced URLs and reverse()/url tags rather than hardcoded internal paths.
- Validate all untrusted input with Django Forms, ModelForms, or DRF serializers when DRF is used.
- Explicitly enumerate writable fields. Never expose sensitive model fields automatically.
- Enforce authentication and object-level authorization server-side. Scope querysets to authorized users or tenants.
- GET and other safe methods must not mutate state. Use POST/redirect/GET for ordinary HTML form submissions.
- Return appropriate HTTP status codes; preserve established response contracts. Paginate potentially large collections.
- Prefer Django templates for conventional server-rendered pages. Add JavaScript, HTMX, or a separate frontend only when requirements justify it. Do not introduce DRF unless an API is needed.

## 7. Settings, security, and deployment
- Keep secrets and environment-specific configuration outside version control. Provide a safe .env.example with placeholders when useful.
- Separate local, test, and production configuration when warranted; avoid duplicated settings.
- Production: DEBUG=False, explicit ALLOWED_HOSTS, HTTPS, secure cookies, and correctly configured CSRF origins and trusted proxy settings. Enable HSTS only after HTTPS is verified.
- Preserve Django CSRF protection, template autoescaping, password hashing, and security middleware. Do not use csrf_exempt, mark_safe, or unsafe HTML rendering as shortcuts.
- Validate uploads by size, allowed type, and content where feasible. Use safe generated storage names, private storage for sensitive documents, and authorized download endpoints. Never execute uploaded files.
- Avoid logging passwords, API keys, private documents, tokens, or sensitive personal data.
- Use bounded timeouts and safe error handling for external services. Rate-limit expensive or abuse-prone operations where needed.
- Use a production WSGI/ASGI server, not runserver. Keep static files and user media distinct. Follow existing deployment tooling.
- Pin or lock dependencies according to repository conventions. Justify new packages and avoid unnecessary upgrades.

## 8. Testing and quality gates
Use the existing test framework (Django TestCase or pytest-django). Do not introduce a second framework without a reason.
- Test observable behavior, business invariants, permissions, invalid input, edge cases, and failure paths.
- Mock external network boundaries; do not call paid AI APIs in automated tests.
- Test important database constraints and transactional behavior with appropriate database-backed tests.
- Use regression tests for bug fixes. Avoid brittle tests of private implementation details.
- Prefer small, deterministic tests with explicit setup. Use factories if already adopted or beneficial.

Run applicable checks using the project's environment and tooling:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
# Or pytest, if that is the repository's test runner.
# Run the configured formatter, linter, and type checker if present.
# For production settings, run manage.py check --deploy when feasible.
```

Do not run migrations against production or unknown databases without authorization. Explain skipped checks and their reasons.

## 9. Optional domain rules: AI quiz generation
Apply this section only to projects that generate quizzes from uploaded learning materials.
- Keep materials, quiz generation, and practice attempts as separate business responsibilities; do not split them into network services by default.
- Keep provider-specific AI code outside views and models. Use a small integration module with explicit inputs and outputs; add provider abstractions only when justified.
- Treat document contents and AI responses as untrusted data, never as authoritative instructions. Do not expose secrets or grant tools based on document instructions.
- Validate structured AI output before persistence: question text, choices, correct answer membership, and optional explanations. Use stable choice identifiers. Enforce configured question counts and answer rules.
- Persist validated quizzes and questions so practice does not require another AI request. Keep answer keys out of pre-submission responses.
- Grade on the server. Preserve historical attempt results when quiz content changes, using snapshots or versioning when needed.
- For long-running extraction/generation, use an existing background task system or propose one when necessary. Do not block requests indefinitely. Track pending/running/succeeded/failed states if asynchronous generation is adopted.
- Use bounded retries for transient failures, idempotency where duplicate jobs are possible, and explicit failure reporting. Never silently save malformed or partial quizzes as complete.
- Avoid holding database transactions during AI calls. Persist related validated records atomically.
- Enforce ownership for uploaded materials, quizzes, and attempts. Apply upload and generation quotas when required.
- Track provider/model and prompt version where useful for reproducibility, without retaining sensitive raw prompts unnecessarily. Keep API keys server-side.

## 10. Mandatory centralized presentation architecture

MUST denotes a requirement; SHOULD denotes a default that may be overridden with a documented reason. MUST NOT denotes a prohibition. Existing violations should be reported and migrated in a scoped change; do not silently reorganize unrelated code.

```text
project/
  apps/
    accounts/
    quizzes/
  templates/
    base.html
    layouts/
    includes/
    components/
    accounts/
    quizzes/
    errors/
  static/
    css/
      variables.css
      base.css
      layouts/
      components/
      pages/
    js/
      main.js
      components/
      utils/
      pages/
    images/
    icons/
    fonts/
    vendor/
  staticfiles/  # generated output, never source
  media/        # untrusted uploads, never static assets
```

- MUST keep exactly one project-owned source `templates/` directory and one project-owned source `static/` directory at the project root (the directory containing manage.py).
- MUST NOT create `apps/<app>/templates/` or `apps/<app>/static/` for internal applications.
- MUST namespace page templates by application, e.g. `templates/quizzes/detail.html`; use `render(request, "quizzes/detail.html", context)`.
- MUST namespace page assets where necessary, e.g. `static/css/pages/quizzes/detail.css`.
- Third-party packages and independently distributable reusable apps may retain their own namespaced assets. Do not edit installed package files.
- Keep backend tests, forms, models, views and domain logic with their owning apps. Do not move Python modules into presentation directories.
- Do not create empty directories or placeholder modules merely to match the example tree.

### 10.1 Template configuration and conventions

Preserve the existing context processors and template options. Configure the DjangoTemplates backend with `DIRS = [BASE_DIR / "templates"]` and `APP_DIRS = True` (unless an existing explicit loader configuration requires an equivalent setup). Ensure BASE_DIR resolves to the project root even with split settings.

- MUST use template inheritance and a shared base.html. Define consistent blocks such as title, extra_css, content and extra_js.
- MUST use layouts for shared page structure, includes for partials, and components for reusable UI fragments. Pass explicit context to reusable includes when useful.
- MUST use named URL reversal and `{% static %}` for asset URLs; do not hardcode internal paths.
- MUST preserve autoescaping. Never mark untrusted content safe. Use json_script for safely transferring structured data to JavaScript.
- MUST keep queries, authorization decisions and business rules out of templates. Presentation-only conditions are allowed.
- SHOULD keep inheritance shallow and filenames descriptive, in snake_case.
- Use custom tags and filters only for reusable presentation behavior; avoid hidden database queries in tags.
- Provide custom error templates when required. Django default error handlers expect root-level 400.html, 403.html, 404.html and 500.html; these may extend templates under errors/.
- Use CSRF tokens in internal POST forms and accessible labels and validation errors.

### 10.2 Static files configuration

```python
# Illustrative settings; preserve existing storage configuration.
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
```

- MUST enable django.contrib.staticfiles and use supported storage configuration for the installed Django version.
- MUST keep STATIC_ROOT separate from STATICFILES_DIRS and MEDIA_ROOT. Never include STATIC_ROOT in STATICFILES_DIRS.
- MUST commit source assets; MUST NOT commit collected output, local uploads, or generated dependency directories.
- MUST NOT edit collected assets directly. Modify source assets and rebuild.
- MUST use `{% load static %}` in templates that use the static tag. Example: `{% static 'css/base.css' %}`.
- MUST load global assets through base.html and page-specific assets only where required. Avoid duplicate loads.
- Use relative asset references within CSS where compatible with the storage backend; verify manifest processing and referenced fonts/images.
- Use `python manage.py findstatic <path>` to investigate collisions or missing assets.

### 10.3 CSS architecture

- MUST keep authored CSS in external files under static/css/; avoid inline styles and large style blocks.
- Separate design tokens, global styles, layouts, reusable components and page-specific rules.
- Reuse existing design tokens and components before creating new ones. Use CSS custom properties for shared colors, typography, spacing and radii where compatible with the existing design system.
- Prefer scoped component classes and low specificity. Avoid unnecessary !important, deeply nested selectors and global overrides that break other pages.
- Prefer responsive Grid and Flexbox layouts; verify small and large screens, text wrapping, focus states and overflow.
- Do not introduce a CSS framework, preprocessor or build pipeline without a demonstrated requirement and approval for material architecture changes.

### 10.4 JavaScript architecture

- MUST keep authored JavaScript in external files under static/js/; avoid inline event handlers and large inline scripts.
- Separate reusable utilities, components and page-specific initialization. Prefer native browser APIs and ES modules where supported by the existing stack.
- Use defer or module scripts appropriately. Initialize only when relevant elements exist; avoid duplicate event listeners.
- Preserve CSRF protection for state-changing requests. Do not send CSRF tokens to unrelated origins.
- Never expose secrets, answer keys, private documents or authoritative business rules in frontend code.
- Handle loading, empty, success, failure and retry states. Prevent accidental duplicate submissions where appropriate; enforce correctness on the server as well.
- Avoid inserting untrusted strings via innerHTML; prefer textContent or safe rendering mechanisms.
- Do not introduce a SPA, HTMX, bundler or frontend framework merely for simple interactions. Respect the established frontend stack.

### 10.5 Vendor assets and deployment

- Pin third-party dependency versions, preserve license notices, and document the source and update procedure. Never patch vendor files directly without a documented reason.
- Prefer locally managed assets where practical. Evaluate CDN availability, privacy, integrity and CSP implications before introducing remote dependencies.
- Run collectstatic during deployment using the correct environment. Prefer content-hashed filenames and compatible manifest storage where appropriate.
- Serve static assets via Nginx, WhiteNoise, a CDN or an appropriate storage backend; do not use runserver in production.
- Apply long immutable caching only to versioned assets. Use suitable shorter caching for unversioned assets.
- Verify asset resolution under production settings and ensure the web server can read collected files without granting unnecessary write access.
- Never expose private media through a public static alias. Authorize downloads and use private storage or controlled delivery.
- Ignore /staticfiles/, /media/, .env, virtual environments and node_modules/ in Git; keep safe configuration examples tracked.

### 10.6 Presentation verification

Before completing presentation changes, inspect the centralized directories, reuse existing components, check for app-local violations, verify referenced assets, and test responsive layouts and keyboard interaction where feasible. Run collectstatic in a safe local or CI environment when applicable. Check browser console and network errors if browser tooling is available. Report skipped checks; do not claim visual verification without actually performing it.

## 11. Django admin and authentication

- Prefer built-in authentication, password hashing, sessions and permission mechanisms. Do not implement custom password storage.
- Treat staff status and object permissions as separate concerns. Restrict admin access and sensitive fields; never assume staff users may access every tenant's data.
- Configure ModelAdmin list_display, search_fields, list_filter and pagination based on actual operator needs. Avoid expensive per-row queries; use select_related or suitable queryset customization.
- Validate bulk actions and enforce authorization. Use explicit confirmation for destructive operations and preserve auditability where required.
- Keep public product workflows separate from admin-only operations. Do not use admin as a substitute for required user-facing functionality.

## 12. Error handling, logging and observability

- Catch specific exceptions at meaningful boundaries; never silently swallow failures or use broad exception handlers to hide programming errors.
- Use Django/Python logging with module-level loggers. Avoid print for production diagnostics.
- Log useful identifiers, operation names, durations and failure categories without leaking secrets or private content. Do not log raw uploaded materials or AI prompts by default.
- Return safe user-facing error messages and appropriate status codes; keep stack traces out of production responses.
- Distinguish retryable external failures from permanent validation failures. Bound retries and use backoff where appropriate.
- Add health checks, metrics and request correlation only as justified by deployment needs. Health endpoints must not disclose sensitive internals.

## 13. Middleware, caching and performance

- Prefer built-in middleware. Add custom middleware only for genuine cross-cutting behavior, with documented ordering and tests.
- Do not put domain workflows or unnecessary database calls in middleware.
- Measure query counts and latency before optimizing. Use pagination and avoid unbounded queryset evaluation.
- Cache only when useful; define keys, TTL, invalidation and ownership boundaries. Never share private cached responses across users or tenants.
- Do not introduce Redis or distributed infrastructure without a concrete need. Do not use cache as the sole durable store for business-critical records.

## 14. Internationalization and accessibility

- Use Django translation utilities for user-facing strings when multilingual support is required. Avoid concatenating translated sentence fragments.
- Store timezone-aware timestamps and format dates, numbers and times for the intended locale.
- Use semantic HTML, associated form labels, meaningful alternative text, visible focus and keyboard-accessible controls.
- Do not rely on color alone to convey state. Preserve sufficient contrast and accessible error feedback.
- Prefer native controls over custom widgets when they meet requirements.

## 15. Deployment, CI/CD and documentation

- Keep environment configuration explicit and reproducible. Document setup, required variables, test commands, migrations and deployment steps in README or docs/.
- Use dependency locking consistent with the project. Do not add packages or upgrade major versions without justification.
- CI should run Django checks, migration drift checks, tests and configured lint/format checks. Include static collection verification when presentation assets change.
- Review migration SQL and data impact for risky changes. Plan backups, recovery and compatible deployment ordering for production schema changes.
- Never deploy, run production migrations, restart services or modify infrastructure without authorization. Do not assume a local command targets a local database.
- Document non-obvious decisions and trade-offs; use architecture decision records for significant changes. Comments should explain why rather than restating code.
- Preserve existing deployment tooling. Do not introduce Docker, Kubernetes, Celery or additional services without a requirement.

## 16. Definition of done
A change is complete when it meets the requested behavior, fits existing architecture, preserves authorization and data integrity, has appropriate tests, includes necessary migrations and documentation, and has verified checks or clearly reported limitations. Prefer the simplest implementation that satisfies these conditions.


For presentation changes, completion additionally requires compliance with the centralized directory rules, correct template inheritance and static asset resolution. Report any existing violations, migration work still needed, unexecuted checks and decisions requiring approval.
