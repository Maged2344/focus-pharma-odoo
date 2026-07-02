# Developer Guide

## Module Rules

- Do not modify Odoo core.
- Add behavior through inheritance and custom models.
- Keep every business domain in its own `focus_*` addon.
- Add security files with every new model.
- Add tests with every business rule.
- Add indexes to high-volume lookup fields.
- Use scheduled jobs or queue workers for heavy calculations.

## Validation

Run parser checks locally for Python and XML before deploying. Run Odoo module installation tests on an environment with Odoo 18 Enterprise and the licensed Enterprise addons available.
