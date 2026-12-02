# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
The HR and accounting staff of a single company in the Dominican Republic who process that company's own payroll. HR registers people, contracts and period events (overtime, absences, bonuses, loans) and calculates the payroll; an accountant reviews, approves and closes it. Supervisors see their own department, employees see their own payslips, and a technical role checks system health without access to salaries. (Confirmed: one company runs its own payroll; not a payroll firm serving clients.)

## Product Purpose
Voltrix ("plataforma de gestión empresarial") brings organization, staff records and payroll into one application. Success is a closed payroll whose amounts are correct, traceable and immutable, produced through calculate → approve → close with separation between who prepares and who approves.

## Positioning
Payroll rules for the Dominican Republic (TSS: AFP, SFS, SRL; INFOTEP; ISR; regalía pascual) kept as effective-dated parameters with their official source, so historic payrolls stay auditable when rates change.

## Operating Context
Used on desktop computers in an office, in repeated sessions around each biweekly or monthly pay date. Work is dense: tables of employees and amounts in RD$, forms, approvals, Excel export and PDF payslips. Runs locally through Docker Compose (Django, PostgreSQL, Nginx); the interface ships its CSS and JS locally and must work without a CDN.

## Capabilities and Constraints
- Roles: Administrador, RRHH, Contador, Supervisor, Programador, Empleado. Visible data depends on role (salaries, national IDs).
- Login with username or email plus password; TOTP two-factor is required to enter /admin/. Not implemented: password reset by email, "remember me", SSO, language switching. The interface must not show controls for features that do not exist.
- Server-rendered Django templates, Bootstrap 5.3 and HTMX 2 bundled locally.
- Out of scope for version 1: SUIR/DGII filings, bank payment files, severance (prestaciones), mobile app.

## Brand Commitments
- Name: Voltrix, written as a wordmark; tagline "Gestión empresarial".
- The user supplied an official palette (binding): primary #2563EB, primary-dark #1D4ED8, accent #38BDF8, background #0B1220, surface #0D1526, text #F8FAFC, muted text #94A3B8, success #34D399, danger #F87171, warning #FBBF24, borders rgba(148,163,184,0.10). Dark interface.
- The user supplied a login design (split hero panel and form panel) that the login screen must follow.
- The user has a logo file that has not been provided yet; until then the existing lightning-bolt mark stands in.
- Language: Spanish (Dominican Republic).

## Evidence on Hand
No real customer names, testimonials or metrics. Do not invent figures, clients or claims on any screen.

## Product Principles
- Amounts must be readable and verifiable at a glance: figures in RD$ with fixed decimals, aligned for comparison.
- Show only what works; never a control for an absent feature.
- The interface states who may do what: permissions and payroll state are always visible.
- Calm and dense over decorative: staff spend long sessions in tables.
